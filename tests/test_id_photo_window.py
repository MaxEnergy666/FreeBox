from threading import Event
from time import monotonic, sleep

from PIL import Image
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton

from freebox.core.errors import TaskCancelled
from freebox.main import create_app
from freebox.tools.image.id_photo import ID_PHOTO_TOOL
from freebox.ui.main_window import MainWindow
from freebox.ui.pages import id_photo
from tests.test_id_photo import write_portrait


def wait(app, page):
    deadline = monotonic() + 8
    while page.task is not None and monotonic() < deadline:
        app.processEvents()
        sleep(0.01)
    assert page.task is None


def test_id_photo_preview_drag_and_custom_export(tmp_path, monkeypatch):
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.resize(820, 605)
    window.show()
    page = window.id_photo_page
    source = tmp_path / "输入 人像.jpg"
    destination = tmp_path / "中文 输出"
    destination.mkdir()
    write_portrait(source)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_: (str(source), ""))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(destination))
    click = Qt.MouseButton.LeftButton
    try:
        window.search.setText("证件照")
        app.processEvents()
        QTest.mouseClick(window.cards[ID_PHOTO_TOOL].findChild(QPushButton), click)
        assert window.stack.currentWidget() is page
        QTest.mouseClick(page.choose, click)
        wait(app, page)
        QTest.qWait(120)
        assert not page.preview.pixmap.isNull()
        canvas = page.original
        before = canvas.crop_rect(canvas.image_rect())
        start = before.center().toPoint()
        QTest.mousePress(canvas, click, pos=start)
        QTest.mouseMove(canvas, start + QPoint(20, 0))
        QTest.mouseRelease(canvas, click, pos=start + QPoint(20, 0))
        assert page.horizontal.value() > 500
        page.preset.setCurrentIndex(2)
        page.photo_width.setValue(240)
        page.photo_height.setValue(330)
        page.background.setCurrentIndex(2)
        page.limit.setChecked(True)
        page.target.setValue(20)
        QTest.mouseClick(page.change_output, click)
        QTest.mouseClick(page.start, click)
        wait(app, page)
        assert page.result.path.parent == destination
        assert "240 × 330 像素" in page.summary.text()
        assert page.result.output_bytes <= 20 * 1024
        assert page.open_file.isVisible()
        with Image.open(page.result.path) as exported:
            assert exported.size == (240, 330)
    finally:
        window.close()
        if page.task is not None:
            page.task.wait(8_000)
        app.processEvents()


def test_id_photo_cancel_button_reports_no_output(tmp_path, monkeypatch):
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    page = window.id_photo_page
    source = tmp_path / "输入.png"
    write_portrait(source)
    entered = Event()

    def export_until_cancel(source, crop, destination, target, cancellation):
        entered.set()
        assert cancellation.wait(4)
        raise TaskCancelled

    monkeypatch.setattr(id_photo, "export_photo", export_until_cancel)
    click = Qt.MouseButton.LeftButton
    try:
        window.open_tool(ID_PHOTO_TOOL)
        page.add_files([str(source)])
        wait(app, page)
        QTest.mouseClick(page.start, click)
        assert entered.wait(3)
        QTest.mouseClick(page.cancel, click)
        wait(app, page)
        assert "已取消" in page.summary.text()
        assert not page.open_file.isVisible()
        assert list(tmp_path.iterdir()) == [source]
    finally:
        window.close()
        if page.task is not None:
            page.task.wait(8_000)
        app.processEvents()
