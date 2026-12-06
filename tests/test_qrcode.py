from pathlib import Path
from threading import Event

import pytest
from PIL import Image

from freebox.core.errors import TaskCancelled, TaskError
from freebox.tools.text.qrcode import (
    MAX_INPUT_BYTES,
    create_qrcode,
    generate_qrcode,
    validate_qrcode_content,
)


def test_validate_content_rejects_blank_and_oversized_values() -> None:
    with pytest.raises(TaskError, match="请先输入"):
        validate_qrcode_content("  \n")

    with pytest.raises(TaskError, match="容量上限"):
        validate_qrcode_content("甲" * 1_000)

    assert validate_qrcode_content("a" * MAX_INPUT_BYTES) == "a" * MAX_INPUT_BYTES


@pytest.mark.parametrize(
    "content",
    [
        "中文二维码测试",
        "https://example.com/path?name=中文&page=2",
        "English text with spaces and symbols !@#$%^&*()",
    ],
)
def test_generate_qrcode_writes_readable_png(content: str, tmp_path: Path) -> None:
    destination = tmp_path / "中文 空格 目录"
    destination.mkdir()
    result = generate_qrcode(content, destination, Event())

    assert result.path == destination / "二维码.png"
    assert result.content == content
    assert result.modules > 0
    with Image.open(result.path) as image:
        image.load()
        assert image.format == "PNG"
        assert image.size[0] == image.size[1]


def test_generate_qrcode_preserves_existing_output(tmp_path: Path) -> None:
    existing = tmp_path / "二维码.png"
    existing.write_bytes(b"existing output")

    result = generate_qrcode("保存测试", tmp_path, Event())

    assert result.path == tmp_path / "二维码 (2).png"
    assert existing.read_bytes() == b"existing output"
    with Image.open(result.path) as image:
        image.load()


def test_generate_qrcode_honours_cancellation(tmp_path: Path) -> None:
    cancellation = Event()
    cancellation.set()

    with pytest.raises(TaskCancelled):
        generate_qrcode("取消测试", tmp_path, cancellation)

    assert list(tmp_path.iterdir()) == []


def test_generate_qrcode_reports_missing_directory(tmp_path: Path) -> None:
    with pytest.raises(TaskError, match="保存文件夹"):
        generate_qrcode("目录测试", tmp_path / "不存在", Event())


def test_create_qrcode_uses_same_pixels_as_export(tmp_path: Path) -> None:
    content = "像素一致性"
    preview = create_qrcode(content, box_size=4)
    result = generate_qrcode(content, tmp_path, Event(), box_size=4)

    with Image.open(result.path) as exported:
        assert exported.convert("RGB").tobytes() == preview.image.tobytes()


def test_progress_reports_real_steps(tmp_path: Path) -> None:
    steps: list[tuple[int, int]] = []
    generate_qrcode(
        "进度", tmp_path, Event(), report_progress=lambda done, total: steps.append((done, total))
    )

    assert steps == [(1, 3), (2, 3), (3, 3)]
