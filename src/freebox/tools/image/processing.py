import errno
import os
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from pathlib import Path
from threading import Event

from PIL import Image, ImageOps, UnidentifiedImageError

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.output import write_output
from freebox.core.tool_registry import ToolInfo

IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
DEFAULT_QUALITY = 90
MAX_PIXELS = Image.MAX_IMAGE_PIXELS

CONVERT_IMAGE_TOOL = ToolInfo(
    id="image-convert",
    title="图片格式转换",
    category="图片处理",
    description="批量转换 JPG、JPEG、PNG、WebP 和 BMP。",
    formats=IMAGE_SUFFIXES,
    icon="image",
)

RESIZE_IMAGE_TOOL = ToolInfo(
    id="image-resize",
    title="图片尺寸调整",
    category="图片处理",
    description="按指定宽高、比例或最大尺寸批量调整图片。",
    formats=IMAGE_SUFFIXES,
    icon="image",
)


class ImageFormat(Enum):
    JPEG = "JPEG"
    PNG = "PNG"
    WEBP = "WEBP"
    BMP = "BMP"

    @property
    def suffix(self) -> str:
        return ".jpg" if self == ImageFormat.JPEG else f".{self.value.lower()}"

    @property
    def supports_alpha(self) -> bool:
        return self in (ImageFormat.PNG, ImageFormat.WEBP)

    @property
    def supports_quality(self) -> bool:
        return self in (ImageFormat.JPEG, ImageFormat.WEBP)

    @property
    def max_dimension(self) -> int | None:
        return {ImageFormat.WEBP: 16_383, ImageFormat.JPEG: 65_500}.get(self)


IMAGE_ENCODERS = tuple(format.value for format in ImageFormat)


class ResizeMode(Enum):
    DIMENSIONS = "dimensions"
    PERCENT = "percent"
    MAXIMUM = "maximum"


@dataclass(frozen=True)
class ConvertOptions:
    format: ImageFormat
    quality: int = DEFAULT_QUALITY
    background: tuple[int, int, int] = (255, 255, 255)

    def validate(self) -> None:
        if self.format.supports_quality and not 1 <= self.quality <= 100:
            raise TaskError("图片质量须为 1 至 100。")


@dataclass(frozen=True)
class ResizeOptions:
    mode: ResizeMode
    width: int = 0
    height: int = 0
    percent: float = 100
    lock_ratio: bool = True

    def validate(self) -> None:
        if self.mode == ResizeMode.PERCENT:
            if not 0 < self.percent < float("inf"):
                raise TaskError("缩放百分比须大于 0。")
        elif min(self.width, self.height) < 0 or not (self.width or self.height):
            raise TaskError("请输入至少一个大于 0 的宽度或高度。")
        elif self.mode == ResizeMode.DIMENSIONS and not self.lock_ratio:
            if not (self.width and self.height):
                raise TaskError("取消保持比例后，请填写宽度和高度。")

    def dimensions(self, original: tuple[int, int]) -> tuple[int, int]:
        if self.mode == ResizeMode.DIMENSIONS and not self.lock_ratio:
            return self.width, self.height
        if self.mode == ResizeMode.PERCENT:
            scale = Fraction(str(self.percent)) / 100
        else:
            width, height = original
            limits = []
            if self.width:
                limits.append(Fraction(self.width, width))
            if self.height:
                limits.append(Fraction(self.height, height))
            if self.mode == ResizeMode.MAXIMUM:
                limits.append(Fraction(1))
            scale = min(limits)
        width, height = original
        return max(1, round(width * scale)), max(1, round(height * scale))


@dataclass(frozen=True)
class ImageResult:
    path: Path
    original_size: tuple[int, int]
    output_size: tuple[int, int]


def _check_size(size: tuple[int, int], format: ImageFormat, *, output: bool = False) -> None:
    width, height = size
    if MAX_PIXELS is not None and width * height > MAX_PIXELS:
        raise TaskError(
            "目标尺寸过大，请减小宽高或缩放比例。" if output else "图片过大，无法处理。"
        )
    if output and format.max_dimension is not None and max(size) > format.max_dimension:
        title = "WebP" if format == ImageFormat.WEBP else "JPG/JPEG"
        raise TaskError(f"{title} 的宽度和高度最多为 {format.max_dimension:,} 像素。")


def _read_image(path: Path, cancellation: Event) -> tuple[Image.Image, ImageFormat, int]:
    try:
        with path.open("rb") as stream:
            file_size = os.fstat(stream.fileno()).st_size
            image = Image.open(stream, formats=IMAGE_ENCODERS)
            if image.format not in IMAGE_ENCODERS:
                raise TaskError("请选择 JPG、JPEG、PNG、WebP 或 BMP 图片。")
            format = ImageFormat(image.format)
            if getattr(image, "n_frames", 1) > 1:
                raise TaskError("暂不支持多帧图片，请选择一张静态图片。")
            _check_size(image.size, format)
            if cancellation.is_set():
                raise TaskCancelled
            ImageOps.exif_transpose(image, in_place=True)
            return image, format, file_size
    except FileNotFoundError as error:
        raise TaskError(f"找不到「{path.name}」，请重新选择。") from error
    except PermissionError as error:
        raise TaskError(f"无法读取「{path.name}」，请检查权限或关闭正在使用它的程序。") from error
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise TaskError("图片过大，无法处理。") from error
    except UnidentifiedImageError as error:
        raise TaskError("无法识别这张图片，文件可能已损坏或格式不受支持。") from error
    except (OSError, ValueError, SyntaxError) as error:
        raise TaskError("无法读取图片内容，文件可能已损坏。") from error


def _grayscale_for_encoding(image: Image.Image) -> Image.Image:
    if image.mode != "I;16":
        return image
    gray = image.point(lambda value: value / 257 + 0.5).convert("L")
    transparent_value = gray.info.pop("transparency", None)
    if transparent_value is not None:
        opacity = [255] * 65_536
        opacity[transparent_value] = 0
        gray.putalpha(image.convert("I").point(opacity, "L"))
    return gray


def _resize(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    if image.size == size:
        return image
    if image.has_transparency_data:
        image = _grayscale_for_encoding(image).convert("RGBA")
    elif image.mode in ("1", "P"):
        image = image.convert("L" if image.mode == "1" else "RGB")
    return image.resize(size, Image.Resampling.LANCZOS)


def _output_image(
    image: Image.Image, format: ImageFormat, background: tuple[int, int, int]
) -> Image.Image:
    if format == ImageFormat.PNG and image.mode != "CMYK":
        return image
    image = _grayscale_for_encoding(image)
    if image.has_transparency_data:
        rgba = image.convert("RGBA")
        if format.supports_alpha:
            return rgba
        flattened = Image.new("RGB", rgba.size, background)
        flattened.paste(rgba, mask=rgba.getchannel("A"))
        return flattened
    if format == ImageFormat.JPEG and image.mode in ("L", "RGB", "CMYK"):
        return image
    return image.convert("RGB")


def _encoding_parameters(
    original: Image.Image, encoded: Image.Image, format: ImageFormat, quality: int
) -> dict:
    parameters = {}
    if format.supports_quality:
        parameters["quality"] = quality
    if format != ImageFormat.BMP:
        source_space = (
            original.mode if original.mode == "CMYK" else Image.getmodebase(original.mode)
        )
        output_space = encoded.mode if encoded.mode == "CMYK" else Image.getmodebase(encoded.mode)
        parameters["icc_profile"] = (
            original.info.get("icc_profile") if source_space == output_space else None
        )
        if exif := original.info.get("exif"):
            parameters["exif"] = exif
    return parameters


def process_image(
    source: Path,
    cancellation: Event,
    *,
    options: ConvertOptions | ResizeOptions,
    output_dir: Path | None = None,
) -> ImageResult:
    options.validate()
    if cancellation.is_set():
        raise TaskCancelled
    destination = output_dir if output_dir is not None else source.parent
    if not destination.is_dir():
        raise TaskError("找不到保存文件夹，请重新选择。")

    original, source_format, _ = _read_image(source, cancellation)
    original_size = original.size
    if isinstance(options, ConvertOptions):
        size = original_size
        format = options.format
        quality = options.quality
        background = options.background
        name = f"{source.stem}{format.suffix}"
    else:
        size = options.dimensions(original_size)
        format = source_format
        quality = DEFAULT_QUALITY
        background = (255, 255, 255)
        name = f"{source.stem} - {size[0]}x{size[1]}{format.suffix}"
    _check_size(size, format, output=True)
    if cancellation.is_set():
        raise TaskCancelled

    encoded = _output_image(_resize(original, size), format, background)
    parameters = _encoding_parameters(original, encoded, format, quality)
    try:
        result = write_output(
            destination,
            name,
            cancellation,
            lambda stream: encoded.save(stream, format=format.value, **parameters),
        )
    except OSError as error:
        if error.errno == errno.ENOSPC:
            raise TaskError("磁盘空间不足，请释放空间后重试。") from error
        raise TaskError("无法保存图片，请检查文件夹权限或更换保存位置。") from error
    except (ValueError, OverflowError) as error:
        raise TaskError("无法按当前设置保存图片，请调整尺寸或选择其他格式。") from error
    return ImageResult(result, original_size, size)
