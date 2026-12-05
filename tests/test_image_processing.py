import errno
from pathlib import Path
from random import Random
from threading import Event

import pytest
from PIL import Image, ImageChops, ImageOps

from freebox.core.errors import TaskCancelled, TaskError
from freebox.tools.image.processing import (
    ConvertOptions,
    ImageFormat,
    ResizeMode,
    ResizeOptions,
    process_image,
)


@pytest.fixture
def transparent_picture(tmp_path):
    source = tmp_path / "半透明 样张.png"
    image = Image.new("RGBA", (96, 64), (225, 75, 35, 128))
    image.paste((225, 75, 35, 0), (0, 0, 32, 64))
    image.paste((225, 75, 35, 255), (64, 0, 96, 64))
    image.save(source)
    return source


@pytest.mark.parametrize("suffix", [".jpg", ".jpeg", ".png", ".webp", ".bmp"])
@pytest.mark.parametrize("target", list(ImageFormat))
def test_convert_every_static_format_preserves_dimensions_and_input(tmp_path, suffix, target):
    source = tmp_path / f"原图{suffix}"
    Image.new("RGB", (37, 61), "#237768").save(source)
    original = source.read_bytes()

    result = process_image(source, Event(), options=ConvertOptions(target))

    assert result.path != source
    with Image.open(result.path) as output:
        output.load()
        assert output.format == target.value
        assert output.size == (37, 61) == result.original_size == result.output_size
    assert source.read_bytes() == original


@pytest.mark.parametrize("target", [ImageFormat.PNG, ImageFormat.WEBP])
def test_conversion_to_alpha_format_preserves_exact_alpha(transparent_picture, target):
    result = process_image(transparent_picture, Event(), options=ConvertOptions(target))
    with Image.open(transparent_picture) as original, Image.open(result.path) as output:
        assert (
            ImageChops.difference(original.getchannel("A"), output.getchannel("A")).getbbox()
            is None
        )


@pytest.mark.parametrize(("target", "tolerance"), [(ImageFormat.BMP, 0), (ImageFormat.JPEG, 3)])
def test_flatten_uses_selected_background_and_blends_edges(transparent_picture, target, tolerance):
    color = (28, 72, 191)
    result = process_image(transparent_picture, Event(), options=ConvertOptions(target, 100, color))
    with Image.open(result.path) as output:
        assert output.mode == "RGB"
        for x, expected in ((8, color), (48, (127, 74, 113)), (88, (225, 75, 35))):
            actual = output.getpixel((x, 30))
            assert all(abs(a - b) <= tolerance for a, b in zip(actual, expected, strict=True))


def test_palette_and_color_key_transparency(tmp_path):
    paletted = Image.new("P", (8, 8), 3)
    paletted.putpalette([0, 0, 0] * 3 + [120, 45, 50])
    source = tmp_path / "索引色.png"
    paletted.save(source, transparency=3)

    result = process_image(source, Event(), options=ConvertOptions(ImageFormat.WEBP))

    with Image.open(result.path) as output:
        assert output.getchannel("A").getextrema() == (0, 0)


def test_16_bit_png_preserves_grayscale_and_transparency_when_flattening(tmp_path):
    source = tmp_path / "灰阶.png"
    original = Image.new("I;16", (3, 1))
    original.putdata([32_768, 48_000, 65_535])
    original.save(source, transparency=48_000)

    color = (15, 60, 200)
    result = process_image(
        source, Event(), options=ConvertOptions(ImageFormat.BMP, background=color)
    )

    with Image.open(result.path) as output:
        assert output.getpixel((0, 0)) == (128, 128, 128)
        assert output.getpixel((1, 0)) == color
        assert output.getpixel((2, 0)) == (255, 255, 255)


@pytest.mark.parametrize("target", [ImageFormat.JPEG, ImageFormat.WEBP])
def test_quality_settings_change_the_encoded_image(tmp_path, target):
    source = tmp_path / "照片.png"
    noise = Random(621).randbytes(180 * 160 * 3)
    Image.frombytes("RGB", (180, 160), noise).save(source)
    small = process_image(source, Event(), options=ConvertOptions(target, quality=15))
    large = process_image(source, Event(), options=ConvertOptions(target, quality=95))

    assert large.path.stat().st_size > small.path.stat().st_size
    assert large.path != small.path
    assert large.output_size == small.output_size == (180, 160)


def test_conversion_normalizes_display_orientation(tmp_path):
    source = tmp_path / "旋转.jpg"
    original = Image.new("RGB", (30, 60), "blue")
    original.paste("red", (0, 0, 30, 30))
    exif = Image.Exif()
    exif[274] = 6
    original.save(source, exif=exif)

    result = process_image(source, Event(), options=ConvertOptions(ImageFormat.PNG))

    with Image.open(result.path) as output, Image.open(source) as source_image:
        assert output.size == result.original_size == (60, 30)
        assert output.getexif().get(274) is None
        assert (
            ImageChops.difference(ImageOps.exif_transpose(source_image), output).getbbox() is None
        )


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        (ResizeOptions(ResizeMode.DIMENSIONS, width=48), (48, 32)),
        (ResizeOptions(ResizeMode.DIMENSIONS, height=48), (72, 48)),
        (ResizeOptions(ResizeMode.DIMENSIONS, width=80, height=30), (45, 30)),
        (ResizeOptions(ResizeMode.DIMENSIONS, width=80, height=30, lock_ratio=False), (80, 30)),
        (ResizeOptions(ResizeMode.PERCENT, percent=62.5), (60, 40)),
        (ResizeOptions(ResizeMode.PERCENT, percent=0.01), (1, 1)),
        (ResizeOptions(ResizeMode.MAXIMUM, width=130, height=100), (96, 64)),
        (ResizeOptions(ResizeMode.MAXIMUM, height=24), (36, 24)),
        (ResizeOptions(ResizeMode.MAXIMUM, width=36), (36, 24)),
    ],
)
def test_resize_modes_keep_expected_pixels_and_transparency(transparent_picture, options, expected):
    result = process_image(transparent_picture, Event(), options=options)
    with Image.open(result.path) as output:
        assert output.size == result.output_size == expected
        assert output.format == "PNG"
        assert output.mode == "RGBA"
    assert result.original_size == (96, 64)


@pytest.mark.parametrize(
    ("options", "message"),
    [
        (ResizeOptions(ResizeMode.DIMENSIONS), "至少一个"),
        (ResizeOptions(ResizeMode.DIMENSIONS, width=16, lock_ratio=False), "填写宽度和高度"),
        (ResizeOptions(ResizeMode.PERCENT, percent=0), "大于 0"),
        (ResizeOptions(ResizeMode.PERCENT, percent=100_000), "目标尺寸过大"),
        (ConvertOptions(ImageFormat.JPEG, quality=0), "图片质量"),
    ],
)
def test_invalid_options_leave_no_outputs(transparent_picture, options, message):
    with pytest.raises(TaskError, match=message):
        process_image(transparent_picture, Event(), options=options)
    assert list(transparent_picture.parent.iterdir()) == [transparent_picture]


def test_save_location_and_existing_file_are_preserved(transparent_picture, tmp_path):
    folder = tmp_path / "自选 输出"
    folder.mkdir()
    existing = folder / transparent_picture.name
    existing.write_bytes(b"keep")

    result = process_image(
        transparent_picture, Event(), options=ConvertOptions(ImageFormat.PNG), output_dir=folder
    )

    assert result.path == folder / "半透明 样张 (2).png"
    assert existing.read_bytes() == b"keep"


def test_missing_unknown_corrupt_and_animated_input_is_reported(tmp_path: Path):
    broken = tmp_path / "损坏.png"
    broken.write_bytes(b"broken")
    truncated = tmp_path / "截断.bmp"
    Image.new("RGB", (100, 100), "black").save(truncated)
    truncated.write_bytes(truncated.read_bytes()[:450])
    animated = tmp_path / "动画.webp"
    first = Image.new("RGB", (20, 20), "red")
    second = Image.new("RGB", (20, 20), "blue")
    first.save(animated, save_all=True, append_images=[second], duration=100)

    for path, error in (
        (tmp_path / "丢失.png", "找不到"),
        (broken, "无法识别"),
        (truncated, "文件可能已损坏"),
        (animated, "多帧图片"),
    ):
        with pytest.raises(TaskError, match=error):
            process_image(path, Event(), options=ConvertOptions(ImageFormat.JPEG))
    assert set(tmp_path.iterdir()) == {broken, truncated, animated}


@pytest.mark.parametrize("cancelled", [True, False])
def test_cancellation_and_write_error_remove_unfinished_images(
    transparent_picture, monkeypatch, cancelled
):
    cancellation = Event()

    def interrupt(image, stream, **kwargs):
        stream.write(b"partial output")
        if cancelled:
            cancellation.set()
        else:
            raise OSError(errno.ENOSPC, "simulated full drive")

    monkeypatch.setattr(Image.Image, "save", interrupt)
    expected = pytest.raises(TaskCancelled) if cancelled else pytest.raises(TaskError, match="磁盘")
    with expected:
        process_image(transparent_picture, cancellation, options=ConvertOptions(ImageFormat.JPEG))
    assert list(transparent_picture.parent.iterdir()) == [transparent_picture]
