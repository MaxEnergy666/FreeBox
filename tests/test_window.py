from time import monotonic, sleep

import pytest
from PySide6.QtCore import QMimeData, QObject, QPoint, QPointF, Qt, QTimer, QUrl, Slot
from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QBoxLayout, QLabel, QPushButton

from freebox.main import create_app
from freebox.tools.document.word_to_pdf import WORD_TOOL
from freebox.tools.file.rename import RENAME_TOOL
from freebox.tools.image.background import BACKGROUND_TOOL
from freebox.ui.main_window import PROJECT_URL, MainWindow


def test_catalog_reflows_and_hides_empty_groups():
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.resize(1120, 780)
    window.show()
    try:
        app.processEvents()
        assert window.catalog.columns.direction() == QBoxLayout.Direction.LeftToRight
        assert all(card.isVisible() for card in window.cards.values())

        window.resize(760, 490)
        app.processEvents()
        assert window.catalog.columns.direction() == QBoxLayout.Direction.TopToBottom
        assert window.home.horizontalScrollBar().maximum() == 0
        window.search.setText("抠图")
        app.processEvents()
        assert not window.groups[WORD_TOOL.category].isVisible()
        assert window.groups[BACKGROUND_TOOL.category].isVisible()
        entry = window.cards[BACKGROUND_TOOL]
        assert entry.accessibleName() == BACKGROUND_TOOL.title
        summary = entry.findChild(QLabel, "CardSummary")
        assert entry.rect().contains(summary.mapTo(entry, summary.rect().bottomRight()))
        QTest.mouseClick(entry, Qt.MouseButton.LeftButton)
        assert window.background_page.isVisible()

        window.show_home()
        window.search.setText("没有这个工具")
        assert window.empty.isVisible()
        assert not window.catalog.isVisible()
        window.search.clear()
        assert window.catalog.isVisible()
        assert all(card.isVisible() for card in window.cards.values())
    finally:
        window.close()
        app.processEvents()


def test_category_navigation_and_global_keyboard_search():
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    try:
        for category, link in window.category_links.items():
            QTest.mouseClick(link, Qt.MouseButton.LeftButton)
            assert link.isChecked()
            assert window.catalog_title.text() == category
            assert {info.category for info, card in window.cards.items() if card.isVisible()} == {
                category
            }
        nav_names = {item.text() for item in window.navigation.findChildren(QPushButton)}
        assert nav_names == {"全部工具", *window.categories}
        window.search.setText("抠图")
        assert window.empty.isVisible()
        window.activateWindow()
        app.processEvents()
        QTest.keyClick(window, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
        assert window.home_link.isChecked()
        assert window.search.hasFocus()
        window.search.setText("抠图")
        QTest.keyClick(window.search, Qt.Key.Key_Return)
        assert window.background_page.isVisible()
    finally:
        window.close()


def test_tool_back_restores_catalog_search_scroll_and_focus():
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.resize(720, 440)
    window.show()
    window.activateWindow()
    app.processEvents()
    click = Qt.MouseButton.LeftButton
    try:
        QTest.mouseClick(window.category_links[WORD_TOOL.category], click)
        assert not window.back_button.isVisible()
        window.search.setFocus()
        window.search.setText("docx")
        QTest.keyClick(window.search, Qt.Key.Key_Return)
        assert window.word_page.isVisible()
        assert window.back_button.isVisible()
        QTest.mouseClick(window.back_button, click)
        assert window.category_links[WORD_TOOL.category].isChecked()
        assert window.search.text() == "docx" and window.search.hasFocus()

        QTest.mouseClick(window.home_link, click)
        entry = window.cards[RENAME_TOOL]
        window.home.ensureWidgetVisible(entry)
        app.processEvents()
        scroll = window.home.verticalScrollBar().value()
        assert scroll > 0
        QTest.mouseClick(entry, click)
        assert window.rename_page.isVisible()
        QTest.keyClick(window, Qt.Key.Key_Left, Qt.KeyboardModifier.AltModifier)
        assert window.home_link.isChecked()
        assert window.home.verticalScrollBar().value() == scroll
        assert entry.hasFocus()
        assert not window.back_button.isVisible()
    finally:
        window.close()


def test_about_project_link_opens_repository():
    class UrlCapture(QObject):
        @Slot(QUrl)
        def capture(self, url):
            opened.append(url.toString())

    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    opened = []
    receiver = UrlCapture()
    QDesktopServices.setUrlHandler("https", receiver, "capture")
    try:
        buttons = {b.text(): b for b in window.findChildren(QPushButton, "Nav")}
        assert "GitHub 项目" not in buttons
        assert window.findChild(QLabel, "ProjectLink") is None
        assert window.findChild(QLabel, "Version") is None
        assert window.findChild(QLabel, "Offline") is None

        def visit_link():
            dialog = app.activeModalWidget()
            try:
                link = dialog.findChild(QLabel, "ProjectLink")
                QTest.mouseClick(
                    link, Qt.MouseButton.LeftButton, pos=QPoint(18, link.height() // 2)
                )
            finally:
                dialog.accept()

        QTimer.singleShot(0, visit_link)
        QTest.mouseClick(buttons["关于 FreeBox"], Qt.MouseButton.LeftButton)
        assert opened == [PROJECT_URL]
    finally:
        QDesktopServices.unsetUrlHandler("https")
        window.close()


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
        QTest.mouseClick(window.cards[WORD_TOOL], Qt.MouseButton.LeftButton)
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
