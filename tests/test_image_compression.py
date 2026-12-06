from pathlib import Path
from random import Random
from threading import Event

import pytest
from PIL import Image, ImageChops

from freebox.core.errors import TaskCancelled, TaskError
from freebox.tools.image.compression import (
    MIN_TARGET_QUALITY,
    CompressionMode,
    CompressionOptions,
    compress_image,
)
from freebox.tools.image.processing import ImageFormat


@pytest.fixture
def textured_image(tmp_path: Path) -> Path:
    source = tmp_path / "输入 图片" / "横向 样张.bmp"
    source.parent.mkdir()
    size = (480, 320)
    pixels = Random(621).randbytes(size[0] * size[1] * 3)
    Image.frombytes("RGB", size, pixels).save(source)
    return source


@pytest.fixture
def alpha_image(tmp_path: Path) -> Path:
    source = tmp_path / "半透明 图片.png"
    size = (192, 128)
    rng = Random(428)
    image = Image.frombytes("RGB", size, rng.randbytes(size[0] * size[1] * 3))
    alpha = Image.new("L", size)
    alpha.paste(128, (64, 0, 128, 128))
    alpha.paste(255, (128, 0, 192, 128))
    image.putalpha(alpha)
    image.save(source)
    return source


@pytest.mark.parametrize("output_format", [ImageFormat.JPEG, ImageFormat.WEBP])
def test_quality_controls_size_and_reports_actual_savings(textured_image, output_format):
    original = textured_image.read_bytes()
    high = compress_image(
        textured_image,
        Event(),
        options=CompressionOptions(CompressionMode.QUALITY, quality=92, format=output_format),
    )
    saved_high = high.path.read_bytes()
    low = compress_image(
        textured_image,
        Event(),
        options=CompressionOptions(CompressionMode.QUALITY, quality=30, format=output_format),
    )

    assert low.path != high.path
    assert low.path.parent == high.path.parent == textured_image.parent
    assert low.output_bytes < high.output_bytes < len(original)
    assert high.path.read_bytes() == saved_high
    assert textured_image.read_bytes() == original
    for result in (high, low):
        assert result.original_bytes == len(original)
        assert result.output_bytes == result.path.stat().st_size
        assert result.reduction_percent == pytest.approx(
            (1 - result.output_bytes / result.original_bytes) * 100
        )
        with Image.open(result.path) as output:
            output.load()
            assert output.format == output_format.value
            assert output.size == result.original_size == result.output_size == (480, 320)


def test_target_accepts_an_exact_byte_limit_without_changing_resolution(textured_image, tmp_path):
    baseline = compress_image(
        textured_image,
        Event(),
        options=CompressionOptions(CompressionMode.QUALITY, quality=MIN_TARGET_QUALITY),
    )
    destination = tmp_path / "保存 目录"
    destination.mkdir()

    result = compress_image(
        textured_image,
        Event(),
        options=CompressionOptions(
            CompressionMode.TARGET, target_bytes=baseline.output_bytes, allow_resize=True
        ),
        output_dir=destination,
    )

    assert result.path.parent == destination
    assert result.output_bytes == result.path.stat().st_size <= baseline.output_bytes
    assert result.output_size == result.original_size == (480, 320)
    with Image.open(result.path) as output:
        output.load()
        assert output.size == (480, 320)


def test_only_explicit_permission_allows_downsizing_for_a_target(textured_image, tmp_path):
    original = textured_image.read_bytes()
    baseline = compress_image(
        textured_image,
        Event(),
        options=CompressionOptions(CompressionMode.QUALITY, quality=MIN_TARGET_QUALITY),
    )
    destination = tmp_path / "压缩 结果"
    destination.mkdir()
    cap = baseline.output_bytes // 2
    with pytest.raises(TaskError, match="未达到目标大小.*允许缩小分辨率"):
        compress_image(
            textured_image,
            Event(),
            options=CompressionOptions(CompressionMode.TARGET, target_bytes=cap),
            output_dir=destination,
        )
    assert list(destination.iterdir()) == []

    result = compress_image(
        textured_image,
        Event(),
        options=CompressionOptions(CompressionMode.TARGET, target_bytes=cap, allow_resize=True),
        output_dir=destination,
    )

    assert result.output_bytes == result.path.stat().st_size <= cap
    assert result.original_size == (480, 320)
    width, height = result.output_size
    assert 0 < width < 480 and 0 < height < 320
    assert abs(width * 320 - height * 480) <= 480
    with Image.open(result.path) as output:
        output.load()
        assert output.size == (width, height)
    assert textured_image.read_bytes() == original


def test_impossible_target_still_fails_with_downsizing_allowed(textured_image):
    original_files = set(textured_image.parent.iterdir())
    with pytest.raises(
        TaskError, match="未达到目标大小（1 字节）。实际尝试的最小结果为 [0-9]+ 字节"
    ):
        compress_image(
            textured_image,
            Event(),
            options=CompressionOptions(CompressionMode.TARGET, target_bytes=1, allow_resize=True),
        )
    assert set(textured_image.parent.iterdir()) == original_files


def test_source_already_within_target_with_no_savings_does_not_create_copy(tmp_path):
    source = tmp_path / "已很小.webp"
    Image.new("RGB", (1, 1), "white").save(source, quality=1)
    original = source.read_bytes()
    with pytest.raises(TaskError, match="原图.*目标范围"):
        compress_image(
            source,
            Event(),
            options=CompressionOptions(
                CompressionMode.TARGET, target_bytes=len(original), allow_resize=True
            ),
        )
    assert list(source.parent.iterdir()) == [source]
    assert source.read_bytes() == original


def test_transparent_png_compresses_to_webp_and_keeps_alpha(alpha_image):
    original = alpha_image.read_bytes()
    result = compress_image(
        alpha_image, Event(), options=CompressionOptions(CompressionMode.QUALITY, quality=58)
    )

    assert result.output_bytes < len(original)
    with Image.open(alpha_image) as source, Image.open(result.path) as output:
        assert output.format == "WEBP"
        assert output.size == source.size
        assert (
            ImageChops.difference(source.getchannel("A"), output.getchannel("A")).getbbox() is None
        )
    assert alpha_image.read_bytes() == original


def test_jpg_requires_an_opaque_source(alpha_image):
    with pytest.raises(TaskError, match="透明"):
        compress_image(
            alpha_image,
            Event(),
            options=CompressionOptions(CompressionMode.QUALITY, format=ImageFormat.JPEG),
        )
    assert list(alpha_image.parent.iterdir()) == [alpha_image]


@pytest.mark.parametrize(
    "options",
    [
        CompressionOptions(CompressionMode.QUALITY, quality=0),
        CompressionOptions(CompressionMode.QUALITY, quality=101),
        CompressionOptions(CompressionMode.TARGET, target_bytes=0),
    ],
)
def test_invalid_options_do_not_write_any_outputs(textured_image, options):
    with pytest.raises(TaskError):
        compress_image(textured_image, Event(), options=options)
    assert list(textured_image.parent.iterdir()) == [textured_image]


@pytest.mark.parametrize("mode", list(CompressionMode))
def test_cancellation_after_encoding_does_not_publish_a_file(textured_image, monkeypatch, mode):
    cancellation = Event()
    original_save = Image.Image.save
    attempts = 0

    def cancel_after_save(image, stream, *args, **kwargs):
        nonlocal attempts
        attempts += 1
        original_save(image, stream, *args, **kwargs)
        cancellation.set()

    monkeypatch.setattr(Image.Image, "save", cancel_after_save)
    with pytest.raises(TaskCancelled):
        compress_image(
            textured_image,
            cancellation,
            options=CompressionOptions(mode, quality=80),
        )
    assert attempts == 1
    assert list(textured_image.parent.iterdir()) == [textured_image]
