import csv
from pathlib import Path
from threading import Event

import pytest
from openpyxl import Workbook, load_workbook

from freebox.core.errors import TaskCancelled, TaskError
from freebox.tools.file.excel_to_csv import (
    convert_sheet,
    inspect_workbook,
)


def make_workbook(path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "销售 数据"
    sheet.append(["名称", "数量", "备注"])
    sheet.append(["中文,逗号", 2, "第一行\n第二行"])
    sheet.append([None, '带"引号"', None])
    formulas = workbook.create_sheet("公式")
    formulas.append(["公式"])
    formulas.append(["=1+1"])
    workbook.save(path)
    workbook.close()


def read_csv(path: Path) -> list[list[str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.reader(stream))


def test_inspect_workbook_reports_sheets_and_missing_formula_cache(tmp_path: Path) -> None:
    source = tmp_path / "中文 空格 工作簿.xlsx"
    make_workbook(source)

    info = inspect_workbook(source)

    assert [sheet.name for sheet in info.sheets] == ["销售 数据", "公式"]
    assert (info.sheets[0].rows, info.sheets[0].columns) == (3, 3)
    assert info.sheets[1].missing_cache == 1
    assert info.missing_cache == 1


def test_convert_sheet_preserves_values_and_excel_compatible_utf8(tmp_path: Path) -> None:
    source = tmp_path / "样例.xlsx"
    make_workbook(source)
    destination = tmp_path / "输出 中文 空格"
    destination.mkdir()

    result = convert_sheet(source, "销售 数据", destination, Event())

    assert result.path == destination / "样例-销售 数据.csv"
    assert result.rows == 3
    assert result.missing_cache == 0
    assert result.path.read_bytes().startswith(b"\xef\xbb\xbf")
    assert read_csv(result.path) == [
        ["名称", "数量", "备注"],
        ["中文,逗号", "2", "第一行\n第二行"],
        ["", '带"引号"', ""],
    ]
    workbook = load_workbook(source, read_only=True, data_only=True)
    try:
        assert workbook["销售 数据"]["A2"].value == "中文,逗号"
    finally:
        workbook.close()


def test_convert_sheet_explains_missing_formula_cache(tmp_path: Path) -> None:
    source = tmp_path / "公式.xlsx"
    make_workbook(source)

    result = convert_sheet(source, "公式", tmp_path, Event())

    assert result.missing_cache == 1
    assert read_csv(result.path) == [["公式"], [""]]


def test_convert_sheet_preserves_existing_output(tmp_path: Path) -> None:
    source = tmp_path / "保护.xlsx"
    make_workbook(source)
    existing = tmp_path / "保护-销售 数据.csv"
    existing.write_text("已有文件", encoding="utf-8")

    result = convert_sheet(source, "销售 数据", tmp_path, Event())

    assert result.path == tmp_path / "保护-销售 数据 (2).csv"
    assert existing.read_text(encoding="utf-8") == "已有文件"
    assert read_csv(result.path)[0] == ["名称", "数量", "备注"]


def test_convert_sheet_honours_cancellation(tmp_path: Path) -> None:
    source = tmp_path / "取消.xlsx"
    make_workbook(source)
    cancellation = Event()
    cancellation.set()

    with pytest.raises(TaskCancelled):
        convert_sheet(source, "销售 数据", tmp_path, cancellation)

    assert list(tmp_path.iterdir()) == [source]


@pytest.mark.parametrize("filename", ["损坏.xlsx", "表格.xls"])
def test_invalid_sources_are_reported(tmp_path: Path, filename: str) -> None:
    source = tmp_path / filename
    source.write_bytes(b"not a workbook")

    with pytest.raises(TaskError):
        inspect_workbook(source)


def test_inspect_workbook_honours_cancellation(tmp_path: Path) -> None:
    source = tmp_path / "取消读取.xlsx"
    make_workbook(source)
    cancellation = Event()
    cancellation.set()

    with pytest.raises(TaskCancelled):
        inspect_workbook(source, cancellation)
