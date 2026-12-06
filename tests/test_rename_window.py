import os
from threading import Event
from time import monotonic, sleep

import pytest
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QPushButton

from freebox.main import create_app
from freebox.tools.file.rename import RENAME_TOOL, rename_file
from freebox.ui.main_window import MainWindow
from freebox.ui.pages import rename


def wait_for_task(app, page) -> None:
    deadline = monotonic() + 10
    while page.task is not None and monotonic() < deadline:
        app.processEvents()
        sleep(0.01)
    assert page.task is None


def test_compact_window_keeps_tool_navigation_readable() -> None:
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.resize(820, 605)
    window.show()
    try:
        app.processEvents()
        window.search.setText("改名")
        app.processEvents()
        open_button = window.cards[RENAME_TOOL].findChild(QPushButton)
        assert open_button.isVisible()
        QTest.mouseClick(open_button, Qt.MouseButton.LeftButton)
        assert window.stack.currentWidget() is window.rename_page
        link = window.tool_links[RENAME_TOOL]
        viewport = window.navigation.viewport()
        assert link.height() >= link.minimumSizeHint().height()
        assert viewport.rect().contains(link.mapTo(viewport, QPoint(0, link.height() - 1)))
        assert window.navigation.verticalScrollBar().maximum() > 0
        window.show_home()
        assert window.navigation.verticalScrollBar().value() == 0
    finally:
        window.close()
        app.processEvents()


@pytest.mark.skipif(os.name != "nt", reason="Windows no-replace rename")
def test_rename_window_confirms_preview_and_reports_skipped_and_late_conflicts(
    monkeypatch, tmp_path
) -> None:
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    page = window.rename_page
    folder = tmp_path / "中文 路径"
    folder.mkdir()
    first = folder / "甲 文档.txt"
    blocked = folder / "乙 文档.jpg"
    last = folder / "丙 文档.docx"
    for source in (first, blocked, last):
        source.write_bytes(source.name.encode())
    existing = folder / "归档 乙 文档.jpg"
    existing.write_bytes(b"existing")
    late = folder / "归档 丙 文档.docx"
    monkeypatch.setattr(
        QFileDialog, "getOpenFileNames", lambda *_: ([str(first), str(blocked), str(last)], "")
    )

    def answer(text):
        dialog = app.activeModalWidget()
        if isinstance(dialog, QMessageBox):
            next(button for button in dialog.buttons() if button.text() == text).click()

    click = Qt.MouseButton.LeftButton
    try:
        app.processEvents()
        window.search.setText("改名")
        assert window.cards[RENAME_TOOL].isVisible()
        QTest.mouseClick(window.tool_links[RENAME_TOOL], click)
        assert window.stack.currentWidget() is page
        QTest.mouseClick(page.choose, click)
        page.affix.setText("归档 ")
        QTest.mouseClick(page.preview, click)
        wait_for_task(app, page)
        assert page.files.topLevelItem(0).text(0) == first.name
        assert page.files.topLevelItem(0).text(1) == "归档 甲 文档.txt"
        assert "已有同名" in page.files.topLevelItem(1).text(2)
        assert not (folder / "归档 甲 文档.txt").exists()

        QTimer.singleShot(0, lambda: answer("取消"))
        QTest.mouseClick(page.apply, click)
        assert "已取消确认" in page.summary.text()
        assert first.exists() and blocked.exists() and last.exists()

        page.affix.setText("临时 ")
        assert not page.apply.isEnabled()
        assert page.files.topLevelItem(0).text(1) == ""
        page.affix.setText("归档 ")
        QTest.mouseClick(page.preview, click)
        wait_for_task(app, page)
        late.write_bytes(b"late")
        QTimer.singleShot(0, lambda: answer("确认改名"))
        QTest.mouseClick(page.apply, click)
        wait_for_task(app, page)
        assert "成功 1 个 · 失败 1 个 · 取消 0 个 · 跳过 1 个" == page.summary.text()
        assert not first.exists()
        assert (folder / "归档 甲 文档.txt").read_bytes() == first.name.encode()
        assert blocked.read_bytes() == blocked.name.encode()
        assert last.read_bytes() == last.name.encode()
        assert existing.read_bytes() == b"existing" and late.read_bytes() == b"late"

        QTest.mouseClick(page.preview, click)
        wait_for_task(app, page)
        assert page.files.topLevelItem(0).text(0) == "归档 甲 文档.txt"
    finally:
        window.close()
        if page.task is not None:
            page.task.wait(10_000)
        app.processEvents()


@pytest.mark.skipif(os.name != "nt", reason="Windows no-replace rename")
def test_stop_keeps_completed_renames_and_leaves_remaining_files(monkeypatch, tmp_path) -> None:
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    page = window.rename_page
    first, second, third = (tmp_path / filename for filename in ("一.txt", "二.txt", "三.txt"))
    for source in (first, second, third):
        source.write_bytes(source.name.encode())
    waiting = Event()

    def controlled_rename(entry, cancellation):
        if entry.source == second:
            waiting.set()
            assert cancellation.wait(10)
        return rename_file(entry, cancellation)

    def accept():
        dialog = app.activeModalWidget()
        if isinstance(dialog, QMessageBox):
            next(button for button in dialog.buttons() if button.text() == "确认改名").click()

    monkeypatch.setattr(rename, "rename_file", controlled_rename)
    click = Qt.MouseButton.LeftButton
    try:
        QTest.mouseClick(window.tool_links[RENAME_TOOL], click)
        page.add_files([str(first), str(second), str(third)])
        page.affix.setText("新 ")
        QTest.mouseClick(page.preview, click)
        wait_for_task(app, page)
        QTimer.singleShot(0, accept)
        QTest.mouseClick(page.apply, click)
        assert waiting.wait(3)
        QTest.mouseClick(page.cancel, click)
        wait_for_task(app, page)
        assert "成功 1 个 · 失败 0 个 · 取消 2 个 · 跳过 0 个" == page.summary.text()
        assert (tmp_path / "新 一.txt").read_bytes() == first.name.encode()
        assert second.read_bytes() == second.name.encode()
        assert third.read_bytes() == third.name.encode()
        assert {item.name for item in tmp_path.iterdir()} == {"新 一.txt", second.name, third.name}
    finally:
        window.close()
        if page.task is not None:
            page.task.wait(10_000)
        app.processEvents()
