from time import monotonic, sleep

import pytest
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from freebox.main import create_app
from freebox.tools.document.word_to_pdf import WORD_TOOL
from freebox.ui.main_window import MainWindow


@pytest.mark.integration
def test_window_drop_batch_and_open_result(tmp_path, word_sample, engine, monkeypatch):
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    try:
        app.processEvents()
        window.search.setText("不存在的工具")
        assert window.empty.isVisible()
        window.search.setText("word pdf")
        assert not window.empty.isVisible()
        QTest.mouseClick(window.tool_links[WORD_TOOL], Qt.MouseButton.LeftButton)
        page = window.word_page
        assert page.isVisible()

        broken = tmp_path / "损坏 文件.docx"
        broken.write_text("invalid", encoding="utf-8")
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path)) for path in (broken, word_sample)])
        enter = QDragEnterEvent(
            QPoint(24, 24),
            Qt.DropAction.CopyAction,
            mime,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        drop = QDropEvent(
            QPointF(24, 24),
            Qt.DropAction.CopyAction,
            mime,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        QApplication.sendEvent(page.drop, enter)
        assert enter.isAccepted()
        QApplication.sendEvent(page.drop, drop)
        assert drop.isAccepted()
        assert page.files.topLevelItemCount() == 2

        QTest.mouseClick(page.start, Qt.MouseButton.LeftButton)
        deadline = monotonic() + 30
        while page.task is not None and monotonic() < deadline:
            app.processEvents()
            sleep(0.02)
        assert page.task is None
        assert "成功 1 / 2" in page.summary.text()
        assert "失败 1" in page.summary.text()
        assert word_sample.with_suffix(".pdf").is_file()
        assert not broken.with_suffix(".pdf").exists()

        opened = []
        monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url) or True)
        QTest.mouseClick(page.open_file, Qt.MouseButton.LeftButton)
        QTest.mouseClick(page.open_folder, Qt.MouseButton.LeftButton)
        assert [url.toLocalFile() for url in opened] == [
            word_sample.with_suffix(".pdf").as_posix(),
            word_sample.parent.as_posix(),
        ]
    finally:
        window.close()
        if window.word_page.task is not None:
            window.word_page.task.wait(30_000)
        app.processEvents()
