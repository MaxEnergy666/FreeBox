from pathlib import Path
from threading import Event
from time import monotonic, sleep

import pytest
from PIL import Image, ImageDraw
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from freebox.core.errors import TaskCancelled, TaskError
from freebox.main import create_app
from freebox.tools.image.background import (
    BACKGROUND_TOOL,
    find_model,
    remove_background,
    save_cutout,
)
from freebox.ui.main_window import MainWindow


@pytest.fixture(scope="module")
def background_model() -> Path:
    model = find_model()
    if not model.is_file():
        pytest.skip("Prepare the background model to run the integration tests.")
    return model


@pytest.fixture
def subject(tmp_path) -> Path:
    path = tmp_path / "物品 样张.png"
    with Image.new("RGBA", (480, 340), (211, 221, 231, 255)) as image:
        draw = ImageDraw.Draw(image)
        draw.ellipse((112, 82, 368, 286), fill=(18, 60, 110, 255))
        draw.ellipse((135, 85, 330, 198), fill=(32, 93, 159, 255))
        draw.rectangle((240, 182, 241, 183), fill=(32, 93, 159, 128))
        image.save(path)
    return path


@pytest.mark.integration
def test_transparent_png_keeps_pixels_and_preexisting_files(subject, tmp_path, background_model):
    source_bytes = subject.read_bytes()
    target = tmp_path / "导出 结果.png"
    marker = b"existing output"
    target.write_bytes(marker)
    cutout = remove_background(subject, Event())

    alpha = cutout.image.getchannel("A")
    assert cutout.image.size == (480, 340)
    assert alpha.getpixel((20, 20)) == 0
    assert alpha.getpixel((235, 180)) >= 248
    assert 0 < alpha.getpixel((240, 182)) <= 128
    assert sum(alpha.histogram()[1:-1]) > 200
    assert cutout.original_preview.getpixel((20, 20))[-1] == 255

    saved = save_cutout(cutout, target, Event())
    assert saved.name == "导出 结果 (2).png"
    assert target.read_bytes() == marker
    assert subject.read_bytes() == source_bytes
    with Image.open(saved) as result:
        assert result.mode == "RGBA"
        assert result.getchannel("A").tobytes() == alpha.tobytes()
    assert set(tmp_path.iterdir()) == {subject, target, saved}


@pytest.mark.integration
def test_flat_image_and_damaged_file_are_reported(tmp_path, background_model):
    blank = tmp_path / "无主体.png"
    with Image.new("RGB", (380, 240), "#29784a") as image:
        image.save(blank)
    broken = tmp_path / "损坏.png"
    broken.write_bytes(b"not an image")

    with pytest.raises(TaskError, match="没有找到清楚的主体"):
        remove_background(blank, Event())
    with pytest.raises(TaskError, match="损坏"):
        remove_background(broken, Event())
    assert set(tmp_path.iterdir()) == {blank, broken}


def test_pre_cancel_does_not_open_image(tmp_path):
    cancellation = Event()
    cancellation.set()
    with pytest.raises(TaskCancelled):
        remove_background(tmp_path / "missing.png", cancellation)


def test_missing_model_has_an_actionable_message(subject, tmp_path):
    with pytest.raises(TaskError, match="完整的 FreeBox"):
        remove_background(subject, Event(), model=tmp_path / "model.onnx")


@pytest.mark.integration
def test_window_has_preview_then_saves_png(subject, tmp_path, background_model, monkeypatch):
    target = tmp_path / "窗口 导出.png"
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(subject), ""))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(target), ""))
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    page = window.background_page

    def wait_for_task():
        # Give the Python worker and the ONNX callback time outside Qt's event loop.
        deadline = monotonic() + 10
        while page.task is not None and monotonic() < deadline:
            app.processEvents()
            sleep(0.02)
        assert page.task is None, page.summary.text()

    try:
        window.search.setText("图片去背景")
        assert window.cards[BACKGROUND_TOOL].isVisible()
        window.open_tool(BACKGROUND_TOOL)
        assert page.isVisible()
        assert not page.save.isEnabled()
        QTest.mouseClick(page.choose, Qt.MouseButton.LeftButton)
        QTest.mouseClick(page.start, Qt.MouseButton.LeftButton)
        wait_for_task()
        assert "预览完成" in page.summary.text()
        assert not page.original.pixmap.isNull() and not page.preview.pixmap.isNull()
        assert not target.exists()
        QTest.mouseClick(page.save, Qt.MouseButton.LeftButton)
        wait_for_task()
        assert "已保存" in page.summary.text()
        with Image.open(target) as saved:
            assert saved.size == (480, 340)
            assert saved.getpixel((20, 20))[-1] == 0
        page.set_source([str(subject)])
        assert not page.save.isEnabled()
    finally:
        window.close()
        if page.task is not None:
            page.task.wait(10_000)
        app.processEvents()
