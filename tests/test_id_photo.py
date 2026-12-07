from random import Random
from threading import Event

import pytest
from PIL import Image, ImageDraw

from freebox.core.errors import TaskCancelled, TaskError
from freebox.tools.image import id_photo
from freebox.tools.image.id_photo import (
    BLUE,
    ONE_INCH,
    RED,
    TWO_INCH,
    WHITE,
    PhotoCrop,
    export_photo,
    load_photo,
    render_photo,
)


def write_portrait(path, *, transparent=False):
    color = (*WHITE, 0) if transparent else WHITE
    mode = "RGBA" if transparent else "RGB"
    size = (600, 900) if transparent else (1000, 720)
    with Image.new(mode, size, color) as image:
        draw = ImageDraw.Draw(image)
        mid = image.width // 2
        draw.ellipse((mid - 72, 120, mid + 72, 320), fill=(120, 78, 53))
        draw.rectangle((mid - 140, 355, mid + 140, image.height), fill=(33, 52, 62))
        draw.rectangle((mid - 39, 390, mid + 39, 470), fill=WHITE)
        image.save(path)


@pytest.mark.parametrize(
    ("source", "size", "zoom"),
    [((1000, 700), ONE_INCH, 100), ((500, 900), TWO_INCH, 240), ((9, 32), (800, 180), 500)],
)
def test_crop_stays_in_bounds_and_keeps_exact_output_aspect(source, size, zoom):
    first = PhotoCrop(size, zoom, 0, 0).region(source)
    last = PhotoCrop(size, zoom, 1000, 1000).region(source)
    assert first[:2] == (0, 0)
    assert last[2:] == (1, 1)
    for x0, y0, x1, y1 in (first, last):
        aspect = (x1 - x0) * source[0] / ((y1 - y0) * source[1])
        assert aspect == pytest.approx(size[0] / size[1])


def test_manual_horizontal_adjustment_changes_exported_region(tmp_path):
    path = tmp_path / "彩色 区域.png"
    image = Image.new("RGB", (600, 200), (0, 120, 60))
    ImageDraw.Draw(image).rectangle((300, 0, 599, 199), fill=(140, 40, 0))
    image.save(path)
    source = load_photo(path, Event())
    left = render_photo(source, PhotoCrop((100, 100), horizontal=0))
    right = render_photo(source, PhotoCrop((100, 100), horizontal=1000))
    assert left.getpixel((50, 50)) == (0, 120, 60)
    assert right.getpixel((50, 50)) == (140, 40, 0)


def test_landscape_plain_background_target_and_already_existing_output(tmp_path):
    directory = tmp_path / "中文 位置"
    directory.mkdir()
    path = directory / "横向 人像.jpg"
    write_portrait(path)
    original = path.read_bytes()
    existing = directory / "横向 人像 - 证件照.jpg"
    existing.write_bytes(b"keep")
    loaded = load_photo(path, Event())
    result = export_photo(loaded, PhotoCrop(ONE_INCH, background=BLUE), directory, 16_384, Event())
    assert result.path.name == "横向 人像 - 证件照 (2).jpg"
    assert result.output_bytes == result.path.stat().st_size <= 16_384
    with Image.open(result.path) as exported:
        assert exported.size == ONE_INCH and exported.info["dpi"] == (300, 300)
        assert exported.getpixel((5, 5)) == pytest.approx(BLUE, abs=4)
        assert exported.getpixel((147, 246)) == pytest.approx(WHITE, abs=4)
    assert path.read_bytes() == original
    assert existing.read_bytes() == b"keep"


def test_portrait_transparency_and_custom_pixel_size(tmp_path):
    path = tmp_path / "竖向 人像.png"
    write_portrait(path, transparent=True)
    loaded = load_photo(path, Event())
    target = (231, 327)
    result = export_photo(loaded, PhotoCrop(target, background=RED), tmp_path, None, Event())
    with Image.open(result.path) as exported:
        assert exported.mode == "RGB" and exported.size == target
        assert exported.getpixel((5, 5)) == pytest.approx(RED, abs=4)
        assert exported.getpixel((115, 76)) == pytest.approx((120, 78, 53), abs=6)
    white = render_photo(loaded, PhotoCrop(TWO_INCH))
    assert white.getpixel((0, 0)) == WHITE


def test_nonuniform_background_can_still_be_cropped_as_is(tmp_path):
    path = tmp_path / "复杂 背景.png"
    image = Image.new("RGB", (240, 200), BLUE)
    ImageDraw.Draw(image).rectangle((120, 0, 239, 199), fill=RED)
    image.save(path)
    loaded = load_photo(path, Event())
    with pytest.raises(TaskError, match="未在裁剪框上方识别到一致"):
        export_photo(loaded, PhotoCrop(ONE_INCH, background=WHITE), tmp_path, None, Event())
    assert list(tmp_path.iterdir()) == [path]
    result = export_photo(loaded, PhotoCrop(ONE_INCH), tmp_path, None, Event())
    with Image.open(result.path) as exported:
        assert exported.getpixel((4, 4)) == pytest.approx(BLUE, abs=4)


def test_unreachable_size_does_not_reduce_dimensions_or_write_a_file(tmp_path):
    path = tmp_path / "细节.png"
    size = (400, 400)
    image = Image.frombytes("RGB", size, Random(11).randbytes(3 * size[0] * size[1]))
    image.save(path)
    source = load_photo(path, Event())
    with pytest.raises(TaskError, match="保留 400 × 400 像素.*试存最小为"):
        export_photo(source, PhotoCrop(size), tmp_path, 1024, Event())
    assert list(tmp_path.iterdir()) == [path]


def test_cancel_during_render_does_not_publish(tmp_path, monkeypatch):
    path = tmp_path / "取消.png"
    write_portrait(path)
    source = load_photo(path, Event())
    cancellation = Event()

    def render_and_cancel(*args):
        cancellation.set()
        return Image.new("RGB", ONE_INCH)

    monkeypatch.setattr(id_photo, "render_photo", render_and_cancel)
    with pytest.raises(TaskCancelled):
        export_photo(source, PhotoCrop(ONE_INCH), tmp_path, None, cancellation)
    assert list(tmp_path.iterdir()) == [path]


def test_exif_rotation_is_applied_before_cropping(tmp_path):
    path = tmp_path / "手机照片.jpg"
    image = Image.new("RGB", (300, 200), BLUE)
    exif = Image.Exif()
    exif[274] = 6
    ImageDraw.Draw(image).rectangle((0, 150, 299, 199), fill=RED)
    image.save(path, exif=exif)
    loaded = load_photo(path, Event())
    assert loaded.image.size == (200, 300)
    result = render_photo(loaded, PhotoCrop((100, 150)))
    assert result.getpixel((6, 60)) == pytest.approx(RED, abs=6)


def test_damaged_image_is_reported(tmp_path):
    path = tmp_path / "损坏.jpg"
    path.write_bytes(b"not a JPG")
    with pytest.raises(TaskError, match="无法识别"):
        load_photo(path, Event())
