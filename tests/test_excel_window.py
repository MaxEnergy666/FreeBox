import csv
from time import monotonic, sleep

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from freebox.main import create_app
from freebox.tools.file.excel_to_csv import EXCEL_TO_CSV_TOOL
from freebox.ui.main_window import MainWindow
from tests.test_excel_to_csv import make_workbook


def wait_for_task(app: QApplication, page) -> None:
    deadline = monotonic() + 15
    while page.task is not None and monotonic() < deadline:
        app.processEvents()
        sleep(0.02)
    assert page.task is None


def test_excel_window_exports_selected_sheet_to_chinese_space_path(tmp_path, monkeypatch) -> None:
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    page = window.excel_page
    source = tmp_path / "输入 表格.xlsx"
    make_workbook(source)
    destination = tmp_path / "输出 中文 空格"
    destination.mkdir()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: (str(source), ""))
    monkeypatch.setattr(
        QFileDialog, "getExistingDirectory", lambda *args, **kwargs: str(destination)
    )
    try:
        app.processEvents()
        window.search.setText("Excel 转 CSV")
        assert window.cards[EXCEL_TO_CSV_TOOL].isVisible()
        assert window.empty.isHidden()
        window.search.clear()

        QTest.mouseClick(window.tool_links[EXCEL_TO_CSV_TOOL], Qt.MouseButton.LeftButton)
        assert window.stack.currentWidget() is page
        QTest.mouseClick(page.choose, Qt.MouseButton.LeftButton)
        wait_for_task(app, page)

        assert page.info is not None
        assert page.sheets.count() == 2
        assert "没有缓存" in page.source_details.text()
        page.sheets.item(1).setCheckState(Qt.CheckState.Unchecked)
        QTest.mouseClick(page.change_output, Qt.MouseButton.LeftButton)
        assert page.destination == destination

        QTest.mouseClick(page.start, Qt.MouseButton.LeftButton)
        wait_for_task(app, page)

        assert len(page.results) == 1
        path = destination / "输入 表格-销售 数据.csv"
        assert page.results[0].path == path
        assert page.results[0].rows == 3
        assert page.open_file.isVisible()
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            assert list(csv.reader(stream))[1][0] == "中文,逗号"
    finally:
        window.close()
        if page.task is not None:
            page.task.wait(15_000)
        app.processEvents()


def test_excel_window_reports_corrupt_file(tmp_path, monkeypatch) -> None:
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    page = window.excel_page
    source = tmp_path / "损坏.xlsx"
    source.write_bytes(b"broken")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: (str(source), ""))
    try:
        QTest.mouseClick(page.choose, Qt.MouseButton.LeftButton)
        wait_for_task(app, page)
        assert "无法读取" in page.summary.text()
        assert not page.start.isEnabled()
        assert not page.results
    finally:
        window.close()
        app.processEvents()
