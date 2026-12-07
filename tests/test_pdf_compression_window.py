from threading import Event
from time import monotonic, sleep

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton

from freebox.core.errors import TaskCancelled
from freebox.main import create_app
from freebox.tools.pdf.compression import PDF_COMPRESS_TOOL
from freebox.ui.main_window import MainWindow
from freebox.ui.pages import pdf_compression
from tests.test_pdf_compression import write_text_pdf


def wait_for_task(app, page):
    deadline = monotonic() + 10
    while page.task is not None and monotonic() < deadline:
        app.processEvents()
        sleep(0.01)
    assert page.task is None


def test_pdf_compression_can_be_opened_from_search_and_saved(tmp_path, monkeypatch):
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    page = window.pdf_compress_page
    source = tmp_path / "输入 样张.pdf"
    write_text_pdf(source)
    destination = tmp_path / "自选 输出"
    destination.mkdir()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_: (str(source), ""))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(destination))
    click = Qt.MouseButton.LeftButton
    try:
        window.search.setText("PDF 压缩")
        app.processEvents()
        entry = window.cards[PDF_COMPRESS_TOOL].findChild(QPushButton)
        assert entry.isVisible()
        QTest.mouseClick(entry, click)
        assert window.stack.currentWidget() is page
        QTest.mouseClick(page.choose, click)
        wait_for_task(app, page)
        assert "2 页" in page.source_details.text()
        assert "原有画质" in page.hint.text()
        page.mode.setCurrentIndex(2)
        assert "变模糊" in page.hint.text()
        QTest.mouseClick(page.change_output, click)
        QTest.mouseClick(page.start, click)
        wait_for_task(app, page)
        assert page.result.path.parent == destination
        assert "已保存" in page.summary.text()
        assert "压缩前" in page.metrics.text() and "压缩后" in page.metrics.text()
        assert page.open_file.isVisible()
    finally:
        window.close()
        if page.task is not None:
            page.task.wait(10_000)
        app.processEvents()


def test_pdf_compression_reports_cancellation_in_the_window(tmp_path, monkeypatch):
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    page = window.pdf_compress_page
    source = tmp_path / "取消.pdf"
    write_text_pdf(source)
    entered = Event()

    def wait_for_cancellation(source, destination, level, cancellation, progress):
        entered.set()
        assert cancellation.wait(4)
        raise TaskCancelled

    monkeypatch.setattr(pdf_compression, "compress_pdf", wait_for_cancellation)
    click = Qt.MouseButton.LeftButton
    try:
        window.open_tool(PDF_COMPRESS_TOOL)
        page.add_files([str(source)])
        wait_for_task(app, page)
        QTest.mouseClick(page.start, click)
        assert entered.wait(3)
        QTest.mouseClick(page.cancel, click)
        wait_for_task(app, page)
        assert "已取消压缩" in page.summary.text()
        assert not page.open_file.isVisible()
        assert list(source.parent.iterdir()) == [source]
    finally:
        window.close()
        if page.task is not None:
            page.task.wait(10_000)
        app.processEvents()
