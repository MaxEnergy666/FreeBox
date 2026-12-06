import errno
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from functools import partial
from io import BytesIO
from math import sqrt
from pathlib import Path
from threading import Event

from PIL import Image

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.output import write_output
from freebox.core.tool_registry import ToolInfo
from freebox.tools.image.processing import (
    IMAGE_SUFFIXES,
    ImageFormat,
    _check_size,
    _encoding_parameters,
    _grayscale_for_encoding,
    _output_image,
    _read_image,
    _resize,
)

DEFAULT_COMPRESSION_QUALITY = 85
MIN_TARGET_QUALITY = 45
MAX_TARGET_QUALITY = 95
MAX_SHRINK_STEPS = 6

COMPRESS_IMAGE_TOOL = ToolInfo(
    id="image-compress",
    title="图片压缩",
    category="图片处理",
    description="按质量或目标大小批量压缩图片。",
    formats=IMAGE_SUFFIXES,
    icon="image",
)


class CompressionMode(Enum):
    QUALITY = "quality"
    TARGET = "target"


@dataclass(frozen=True)
class CompressionOptions:
    mode: CompressionMode
    quality: int = DEFAULT_COMPRESSION_QUALITY
    target_bytes: int = 100 * 1024
    allow_resize: bool = False
    format: ImageFormat = ImageFormat.WEBP

    def validate(self) -> None:
        if self.format not in (ImageFormat.WEBP, ImageFormat.JPEG):
            raise TaskError("请选择 WebP 或 JPG 作为输出格式。")
        if self.mode == CompressionMode.QUALITY and not 1 <= self.quality <= 100:
            raise TaskError("图片质量须为 1 至 100。")
        if self.mode == CompressionMode.TARGET and self.target_bytes < 1:
            raise TaskError("目标大小须大于 0。")


@dataclass(frozen=True)
class CompressionResult:
    path: Path
    original_size: tuple[int, int]
    output_size: tuple[int, int]
    original_bytes: int
    output_bytes: int

    @property
    def reduction_percent(self) -> float:
        return (self.original_bytes - self.output_bytes) / self.original_bytes * 100


def _encode(
    original: Image.Image,
    encoded: Image.Image,
    format: ImageFormat,
    cancellation: Event,
    quality: int,
) -> bytes:
    if cancellation.is_set():
        raise TaskCancelled
    parameters = _encoding_parameters(original, encoded, format, quality)
    if format == ImageFormat.JPEG:
        parameters["optimize"] = True
    try:
        with BytesIO() as data:
            encoded.save(data, format=format.value, **parameters)
            if cancellation.is_set():
                raise TaskCancelled
            return data.getvalue()
    except (OSError, ValueError, OverflowError) as error:
        raise TaskError("无法按当前设置压缩图片，请尝试其他输出格式。") from error


def _fit_quality(encode: Callable[[int], bytes], limit: int) -> tuple[bytes | None, int]:
    best = encode(MAX_TARGET_QUALITY)
    smallest = len(best)
    if smallest <= limit:
        return best, smallest

    # Encoded byte counts are approximately monotonic, with exceptions in WebP.
    # Probe just above the floor as well when the first minimum-quality encode misses.
    for candidate_quality in (MIN_TARGET_QUALITY, MIN_TARGET_QUALITY + 5, MIN_TARGET_QUALITY + 10):
        trial = encode(candidate_quality)
        smallest = min(smallest, len(trial))
        if len(trial) <= limit:
            best = trial
            break
    else:
        return None, smallest

    low, high = candidate_quality + 1, MAX_TARGET_QUALITY - 1
    while low <= high:
        quality = (low + high) // 2
        trial = encode(quality)
        smallest = min(smallest, len(trial))
        if len(trial) <= limit:
            best = trial
            low = quality + 1
        else:
            high = quality - 1
    return best, smallest


def _with_long_edge(original_size: tuple[int, int], edge: int) -> tuple[int, int]:
    scale = edge / max(original_size)
    return max(1, round(original_size[0] * scale)), max(1, round(original_size[1] * scale))


def _for_target(
    original: Image.Image,
    original_bytes: int,
    options: CompressionOptions,
    cancellation: Event,
) -> tuple[bytes, tuple[int, int]]:
    limit = min(options.target_bytes, original_bytes - 1)
    resize_allowed = options.allow_resize and original_bytes > options.target_bytes
    edge = max(original.size)
    if resize_allowed and options.format.max_dimension is not None:
        edge = min(edge, options.format.max_dimension)

    smallest: int | None = None
    for _ in range(MAX_SHRINK_STEPS + 1):
        if cancellation.is_set():
            raise TaskCancelled
        size = _with_long_edge(original.size, edge)
        _check_size(size, options.format, output=True)
        encoded = _output_image(_resize(original, size), options.format, (255, 255, 255))
        encode = partial(_encode, original, encoded, options.format, cancellation)
        result, smallest_at_size = _fit_quality(encode, limit)
        if result is not None:
            return result, size
        smallest = smallest_at_size if smallest is None else min(smallest, smallest_at_size)
        if not resize_allowed or edge == 1:
            break
        scale = max(0.25, min(0.9, sqrt(limit / smallest_at_size) * 0.95))
        edge = max(1, min(edge - 1, int(edge * scale)))

    if original_bytes <= options.target_bytes:
        raise TaskError(
            f"原图已在目标范围内（{original_bytes:,} 字节），当前设置未生成更小的文件。"
        )
    message = (
        f"未达到目标大小（{options.target_bytes:,} 字节）。实际尝试的最小结果为 {smallest:,} 字节。"
    )
    hint = "请提高目标大小。" if resize_allowed else "请提高目标大小，或允许缩小分辨率。"
    raise TaskError(message + hint)


def compress_image(
    source: Path,
    cancellation: Event,
    *,
    options: CompressionOptions,
    output_dir: Path | None = None,
) -> CompressionResult:
    options.validate()
    if cancellation.is_set():
        raise TaskCancelled
    destination = output_dir if output_dir is not None else source.parent
    if not destination.is_dir():
        raise TaskError("找不到保存文件夹，请重新选择。")

    original, _, original_bytes = _read_image(source, cancellation)
    if cancellation.is_set():
        raise TaskCancelled
    if options.format == ImageFormat.JPEG and original.has_transparency_data:
        alpha = _grayscale_for_encoding(original).convert("RGBA").getchannel("A")
        if alpha.getextrema()[0] < 255:
            raise TaskError("JPG 无法保留此图片的透明区域，请选择 WebP。")
    if options.mode == CompressionMode.QUALITY:
        size = original.size
        _check_size(size, options.format, output=True)
        encoded = _output_image(original, options.format, (255, 255, 255))
        data = _encode(original, encoded, options.format, cancellation, options.quality)
        if len(data) >= original_bytes:
            raise TaskError(
                f"当前设置无法减小文件。原图 {original_bytes:,} 字节，"
                f"尝试结果 {len(data):,} 字节。请降低质量或选择其他格式。"
            )
    else:
        data, size = _for_target(original, original_bytes, options, cancellation)
    try:
        name = f"{source.stem} - 压缩{options.format.suffix}"
        path = write_output(destination, name, cancellation, lambda stream: stream.write(data))
    except OSError as error:
        if error.errno == errno.ENOSPC:
            raise TaskError("磁盘空间不足，请释放空间后重试。") from error
        raise TaskError("无法保存图片，请检查文件夹权限或更换保存位置。") from error
    return CompressionResult(path, original.size, size, original_bytes, len(data))
