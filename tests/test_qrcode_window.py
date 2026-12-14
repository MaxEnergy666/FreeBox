from pathlib import Path
from time import monotonic, sleep

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from freebox.main import create_app
from freebox.tools.text.qrcode import QRCODE_TOOL
from freebox.ui.main_window import MainWindow


def finish_task(app: QApplication, page) -> None:
    deadline = monotonic() + 15
    while page.task is not None and monotonic() < deadline:
        app.processEvents()
        sleep(0.02)
    assert page.task is None


def test_qrcode_window_generates_into_chinese_space_path(tmp_path, monkeypatch) -> None:
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    page = window.qrcode_page
    destination = tmp_path / "中文 空格 输出"
    destination.mkdir()
    monkeypatch.setattr(
        QFileDialog,
        "getExistingDirectory",
        lambda *args, **kwargs: str(destination),
    )
    try:
        app.processEvents()
        assert window.cards[QRCODE_TOOL].isVisible()
        for term in ("二维码", "QR", "qr code", "QrCode", " QR  Code "):
            window.search.setText(term)
            assert window.cards[QRCODE_TOOL].isVisible()
            assert window.empty.isHidden()
        window.search.clear()

        QTest.mouseClick(window.cards[QRCODE_TOOL], Qt.MouseButton.LeftButton)
        assert page.isVisible()

        QTest.mouseClick(page.change_output, Qt.MouseButton.LeftButton)
        assert page.destination == destination

        page.content.setPlainText("https://example.com/?name=中文&page=2")
        app.processEvents()
        assert page.preview.pixmap() is not None
        page.filename.setText("样张.png")
        QTest.mouseClick(page.start, Qt.MouseButton.LeftButton)
        finish_task(app, page)

        assert page.result is not None
        assert page.result.path == destination / "样张.png"
        assert page.result.path.stat().st_size > 0
        assert page.open_file.isVisible()
        assert page.open_folder.isVisible()

        QTest.mouseClick(page.start, Qt.MouseButton.LeftButton)
        finish_task(app, page)
        assert page.result.path == destination / "样张 (2).png"
        assert (destination / "样张.png").stat().st_size > 0
    finally:
        window.close()
        if page.task is not None:
            page.task.wait(15_000)
        app.processEvents()


def test_qrcode_window_rejects_blank_and_oversized_content(tmp_path) -> None:
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    page = window.qrcode_page
    page.destination = Path(tmp_path)
    try:
        QTest.mouseClick(page.start, Qt.MouseButton.LeftButton)
        assert "请先输入" in page.summary.text()
        assert page.task is None

        page.content.setPlainText("甲" * 1_000)
        app.processEvents()
        assert "内容过长" in page.preview_hint.text()
        QTest.mouseClick(page.start, Qt.MouseButton.LeftButton)
        assert "内容过长" in page.summary.text()
        assert page.task is None
        assert list(Path(tmp_path).iterdir()) == []
    finally:
        window.close()
        app.processEvents()
