import errno
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from threading import Event

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.output import write_output
from freebox.core.tool_registry import ToolInfo
from freebox.tools.image.compression import _fit_quality
from freebox.tools.image.processing import (
    DEFAULT_QUALITY,
    IMAGE_SUFFIXES,
    ImageFormat,
    _check_size,
    _grayscale_for_encoding,
    _read_image,
)

ID_PHOTO_TOOL = ToolInfo(
    "id-photo",
    "证件照裁剪",
    "图片处理",
    "裁剪一寸、二寸或自定义尺寸的证件照。",
    IMAGE_SUFFIXES,
    "image",
)

ONE_INCH = (295, 413)
TWO_INCH = (413, 579)
WHITE = (255, 255, 255)
BLUE = (67, 142, 219)
RED = (215, 48, 58)
PREVIEW_SOURCE_EDGE = 1100
BACKGROUND_MASK_EDGE = 1100

type Size = tuple[int, int]
type Color = tuple[int, int, int]
type Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class PhotoSource:
    path: Path
    image: Image.Image
    preview: Image.Image


@dataclass(frozen=True)
class PhotoCrop:
    size: Size
    zoom: int = 100
    horizontal: int = 500
    vertical: int = 500
    background: Color | None = None

    def region(self, source_size: Size) -> Box:
        """Return the crop as fractions of the oriented source dimensions."""
        width, height = source_size
        target_width, target_height = self.size
        scale = min(width / target_width, height / target_height) * 100 / self.zoom
        w = min(1.0, target_width * scale / width)
        h = min(1.0, target_height * scale / height)
        x = (1 - w) * self.horizontal / 1000
        y = (1 - h) * self.vertical / 1000
        return x, y, min(1.0, x + w), min(1.0, y + h)


@dataclass(frozen=True)
class PhotoResult:
    path: Path
    size: Size
    output_bytes: int


def _check_cancelled(cancellation: Event) -> None:
    if cancellation.is_set():
        raise TaskCancelled


def load_photo(path: Path, cancellation: Event) -> PhotoSource:
    _check_cancelled(cancellation)
    image, _, _ = _read_image(path, cancellation)
    image = _grayscale_for_encoding(image)
    image = image.convert("RGBA" if image.has_transparency_data else "RGB")
    preview = image.copy()
    preview.thumbnail((PREVIEW_SOURCE_EDGE, PREVIEW_SOURCE_EDGE), Image.Resampling.LANCZOS)
    _check_cancelled(cancellation)
    return PhotoSource(path, image, preview)


def _background_mask(photo: Image.Image) -> Image.Image:
    working = photo.copy()
    working.thumbnail((BACKGROUND_MASK_EDGE, BACKGROUND_MASK_EDGE), Image.Resampling.LANCZOS)
    width, height = working.size
    patch = max(1, min(width, height) // 15)
    left = ImageStat.Stat(working.crop((0, 0, patch, patch))).median
    right = ImageStat.Stat(working.crop((width - patch, 0, width, patch))).median
    if max(abs(a - b) for a, b in zip(left, right, strict=True)) > 25:
        raise TaskError("未在裁剪框上方识别到一致的纯色背景，可保留原背景或调整裁剪框。")
    reference = tuple((a + b) // 2 for a, b in zip(left, right, strict=True))
    red, green, blue = ImageChops.difference(
        working, Image.new("RGB", working.size, reference)
    ).split()
    distance = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    candidates = distance.point([255 if difference <= 28 else 0 for difference in range(256)])
    # The padding connects all four edges. Matching regions isolated inside the subject stay intact.
    padded = Image.new("L", (width + 2, height + 2), 255)
    padded.paste(candidates, (1, 1))
    ImageDraw.floodfill(padded, (0, 0), 128)
    mask = padded.crop((1, 1, width + 1, height + 1)).point(
        [255 if value == 128 else 0 for value in range(256)]
    )
    if mask.getbbox() is None:
        raise TaskError("未找到可以替换的纯色背景，可保留原背景或调整裁剪框。")
    if mask.size != photo.size:
        mask = mask.resize(photo.size, Image.Resampling.BILINEAR)
    return mask.filter(ImageFilter.GaussianBlur(0.6))


def render_photo(
    source: PhotoSource, crop: PhotoCrop, *, preview_edge: int | None = None
) -> Image.Image:
    if min(crop.size) < 1:
        raise TaskError("宽度和高度都须大于 0。")
    if not 100 <= crop.zoom <= 500 or not (
        0 <= crop.horizontal <= 1000 and 0 <= crop.vertical <= 1000
    ):
        raise TaskError("裁剪范围无效，请重新调整。")
    _check_size(crop.size, ImageFormat.JPEG, output=True)

    region = crop.region(source.image.size)
    image = source.image if preview_edge is None else source.preview
    width, height = image.size
    x0, y0, x1, y1 = region
    box = (x0 * width, y0 * height, x1 * width, y1 * height)
    size = crop.size
    if preview_edge is not None and max(size) > preview_edge:
        ratio = preview_edge / max(size)
        size = (max(1, round(size[0] * ratio)), max(1, round(size[1] * ratio)))
    photo = image.resize(size, Image.Resampling.LANCZOS, box=box)
    if photo.mode == "RGBA" and photo.getchannel("A").getextrema()[0] < 255:
        canvas = Image.new("RGB", size, crop.background or WHITE)
        canvas.paste(photo, mask=photo.getchannel("A"))
        return canvas

    photo = photo.convert("RGB")
    if crop.background is None:
        return photo
    new_background = Image.new("RGB", size, crop.background)
    return Image.composite(new_background, photo, _background_mask(photo))


def export_photo(
    source: PhotoSource,
    crop: PhotoCrop,
    destination: Path,
    target_bytes: int | None,
    cancellation: Event,
) -> PhotoResult:
    _check_cancelled(cancellation)
    if not destination.is_dir():
        raise TaskError("找不到保存文件夹，请重新选择。")
    if target_bytes is not None and target_bytes < 1:
        raise TaskError("目标大小须大于 0。")
    image = render_photo(source, crop)

    def encode(quality: int) -> bytes:
        _check_cancelled(cancellation)
        try:
            with BytesIO() as stream:
                image.save(stream, "JPEG", quality=quality, optimize=True, dpi=(300, 300))
                _check_cancelled(cancellation)
                return stream.getvalue()
        except (OSError, ValueError, OverflowError) as error:
            raise TaskError("无法编码这张证件照，请检查尺寸后重试。") from error

    if target_bytes is None:
        data = encode(DEFAULT_QUALITY)
    else:
        data, smallest = _fit_quality(encode, target_bytes)
        if data is None:
            width, height = crop.size
            raise TaskError(
                f"保留 {width} × {height} 像素时未达到目标大小（{target_bytes:,} 字节）。"
                f"试存最小为 {smallest:,} 字节，未生成文件。请提高目标大小。"
            )
    try:
        path = write_output(
            destination,
            f"{source.path.stem} - 证件照.jpg",
            cancellation,
            lambda stream: stream.write(data),
        )
    except OSError as error:
        if error.errno == errno.ENOSPC:
            raise TaskError("磁盘空间不足，请释放空间后重试。") from error
        raise TaskError("无法保存证件照，请检查权限或更换保存位置。") from error
    return PhotoResult(path, crop.size, len(data))
