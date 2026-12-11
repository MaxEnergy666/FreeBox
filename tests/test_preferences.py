from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from freebox.main import create_app
from freebox.tools.document.word_to_pdf import WORD_TOOL
from freebox.tools.image.background import BACKGROUND_TOOL
from freebox.tools.text.qrcode import QRCODE_TOOL
from freebox.ui.main_window import MainWindow
from freebox.ui.preferences import Preferences


def store_at(path: Path) -> Preferences:
    return Preferences(QSettings(str(path), QSettings.Format.IniFormat))


def test_home_theme_button_keeps_search_and_remembers_choice(tmp_path):
    settings_file = tmp_path / "appearance.ini"
    app = QApplication.instance() or create_app()
    window = MainWindow(store_at(settings_file))
    try:
        window.show()
        light = app.palette().color(QPalette.ColorRole.Window)
        assert window.theme_toggle.accessibleName() == "深色模式"
        assert window.theme_toggle.height() < window.search.height()
        assert not window.theme_toggle.isChecked()
        window.search.setText("PDF")
        QTest.mouseClick(window.theme_toggle, Qt.MouseButton.LeftButton)
        assert window.theme_toggle.isChecked()
        assert window.search.text() == "PDF"
        assert app.palette().color(QPalette.ColorRole.Window).lightness() < light.lightness()
        view = window.page_views[window.background_page]
        assert not view.styleSheet()
        window.open_tool(BACKGROUND_TOOL)
        assert view.property("freeboxStyledDark") is True
        window.show_home()
        QTest.mouseClick(window.theme_toggle, Qt.MouseButton.LeftButton)
        assert view.property("freeboxStyledDark") is True
        window.open_tool(BACKGROUND_TOOL)
        assert view.property("freeboxStyledDark") is False
        window.show_home()
        QTest.mouseClick(window.theme_toggle, Qt.MouseButton.LeftButton)
    finally:
        window.close()

    reopened = MainWindow(store_at(settings_file))
    try:
        reopened.show()
        assert reopened.theme_toggle.isChecked()
        reopened.theme_toggle.setFocus()
        QTest.keyClick(reopened.theme_toggle, Qt.Key.Key_Space)
        assert not reopened.theme_toggle.isChecked()
        assert app.palette().color(QPalette.ColorRole.Window) == light
        assert not store_at(settings_file).dark_mode()
    finally:
        reopened.close()


def test_default_folder_survives_reopen_and_exports(tmp_path, monkeypatch):
    settings_file = tmp_path / "settings.ini"
    destination = tmp_path / "默认 导出"
    destination.mkdir()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(destination))
    app = QApplication.instance() or create_app()
    original = MainWindow(store_at(settings_file))
    original.show()
    try:
        QTest.mouseClick(original.settings_link, Qt.MouseButton.LeftButton)
        QTest.mouseClick(original.settings_page.choose_folder, Qt.MouseButton.LeftButton)
        assert original.settings_page.status.text() == "设置已保存。"
    finally:
        original.close()

    reopened = MainWindow(store_at(settings_file))
    reopened.show()
    try:
        reopened.open_tool(QRCODE_TOOL)
        assert reopened.qrcode_page.output_location.text() == str(destination)
        reopened.qrcode_page.content.setPlainText("FreeBox local settings test")
        QTest.mouseClick(reopened.qrcode_page.start, Qt.MouseButton.LeftButton)
        for _ in range(150):
            if reopened.qrcode_page.task is None:
                break
            QTest.qWait(20)
        assert reopened.qrcode_page.task is None
        assert len(list(destination.glob("*.png"))) == 1
        output = next(destination.iterdir())
        output.unlink()
        destination.rmdir()
        reopened.show_settings()
        assert "已不可用" in reopened.settings_page.status.text()
        reopened.settings_page.reset.click()
        assert store_at(settings_file).configured_folder() is None
    finally:
        reopened.close()
        app.processEvents()


def test_keyboard_find_alias_opens_tool_and_reaches_controls(tmp_path):
    app = QApplication.instance() or create_app()
    window = MainWindow(store_at(tmp_path / "keyboard.ini"))
    window.resize(760, 460)
    window.show()
    window.activateWindow()
    app.processEvents()
    try:
        QTest.keyClick(window, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
        assert window.search.hasFocus()
        window.search.insert("抠图")
        QTest.keyClick(window.search, Qt.Key.Key_Return)
        assert window.tools[BACKGROUND_TOOL].isVisible()
        for _ in range(10):
            focused = QApplication.focusWidget()
            if focused is window.background_page.choose:
                break
            QTest.keyClick(focused, Qt.Key.Key_Tab)
        assert window.background_page.choose.hasFocus()

        window.open_tool(QRCODE_TOOL)
        window.qrcode_page.content.setFocus()
        window.qrcode_page.content.insertPlainText("FreeBox")
        QTest.keyClick(window.qrcode_page.content, Qt.Key.Key_Tab)
        assert window.qrcode_page.filename.hasFocus()
        assert window.qrcode_page.content.toPlainText() == "FreeBox"
    finally:
        window.close()
        app.processEvents()


def test_word_does_not_scroll_to_fit_unrelated_tools(tmp_path):
    app = QApplication.instance() or create_app()
    window = MainWindow(store_at(tmp_path / "layout.ini"))
    window.resize(1150, 770)
    window.show()
    try:
        window.open_tool(WORD_TOOL)
        app.processEvents()
        view = window.page_views[window.word_page]
        assert view.verticalScrollBar().maximum() == 0
        start = window.word_page.start
        assert view.viewport().rect().contains(start.mapTo(view.viewport(), start.rect().center()))
    finally:
        window.close()
        app.processEvents()
