import csv
import errno
import re
from dataclasses import dataclass
from io import TextIOWrapper
from pathlib import Path
from threading import Event
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.output import write_output
from freebox.core.tool_registry import ToolInfo

EXCEL_TO_CSV_TOOL = ToolInfo(
    id="excel-to-csv",
    title="Excel 转 CSV",
    category="文本工具",
    description="选择工作表，导出为 Excel 可打开的 UTF-8 CSV。",
    formats=(".xlsx",),
    icon="document",
)

MAX_FILENAME_LENGTH = 120
_INVALID_NAME_CHARS = re.compile(r"[\\/:*?\"<>|\x00-\x1f]")


@dataclass(frozen=True)
class SheetInfo:
    name: str
    rows: int
    columns: int
    missing_cache: int


@dataclass(frozen=True)
class WorkbookInfo:
    path: Path
    sheets: tuple[SheetInfo, ...]
    missing_cache: int


@dataclass(frozen=True)
class CsvResult:
    path: Path
    sheet: str
    rows: int
    missing_cache: int


def _validate_source(source: Path) -> None:
    if source.suffix.lower() != ".xlsx":
        raise TaskError("请选择 .xlsx 格式的 Excel 文件。")
    if not source.is_file():
        raise TaskError("找不到所选文件，请重新选择。")


def _open_workbook(path: Path, data_only: bool):
    try:
        return load_workbook(path, read_only=True, data_only=data_only, keep_links=False)
    except (BadZipFile, InvalidFileException, OSError, ValueError, KeyError, TypeError) as error:
        raise TaskError("无法读取这个 Excel 文件，可能已损坏、加密或格式不受支持。") from error


def inspect_workbook(source: Path, cancellation: Event | None = None) -> WorkbookInfo:
    _validate_source(source)
    values = _open_workbook(source, data_only=True)
    formulas = _open_workbook(source, data_only=False)
    try:
        if cancellation is not None and cancellation.is_set():
            raise TaskCancelled
        if values.sheetnames != formulas.sheetnames:
            raise TaskError("工作表信息不一致，请确认文件未被其他程序修改。")
        sheets: list[SheetInfo] = []
        total_missing = 0
        for name in values.sheetnames:
            if cancellation is not None and cancellation.is_set():
                raise TaskCancelled
            value_sheet = values[name]
            formula_sheet = formulas[name]
            rows = 0
            columns = 0
            missing = 0
            for values_row, formulas_row in zip(
                value_sheet.iter_rows(values_only=True),
                formula_sheet.iter_rows(),
                strict=False,
            ):
                rows += 1
                columns = max(columns, len(values_row))
                for value_cell, formula_cell in zip(values_row, formulas_row, strict=False):
                    if formula_cell.data_type == "f" and value_cell is None:
                        missing += 1
            sheets.append(SheetInfo(name, rows, columns, missing))
            total_missing += missing
        if not sheets:
            raise TaskError("这个工作簿没有可导出的工作表。")
        return WorkbookInfo(source, tuple(sheets), total_missing)
    finally:
        values.close()
        formulas.close()


def _output_name(workbook_name: str, sheet_name: str) -> str:
    safe_sheet = _INVALID_NAME_CHARS.sub("_", sheet_name).strip() or "工作表"
    name = f"{workbook_name}-{safe_sheet}.csv"
    if len(name) > MAX_FILENAME_LENGTH:
        name = f"{name[: MAX_FILENAME_LENGTH - 4]}.csv"
    return name


def _cell_text(value: object) -> str:
    return "" if value is None else str(value)


def convert_sheet(
    source: Path,
    sheet: str,
    destination: Path,
    cancellation: Event,
    info: WorkbookInfo | None = None,
) -> CsvResult:
    _validate_source(source)
    if not destination.is_dir():
        raise TaskError("找不到保存文件夹，请重新选择。")
    if cancellation.is_set():
        raise TaskCancelled
    details = info
    if details is None or details.path != source:
        details = inspect_workbook(source, cancellation)
    match = next((item for item in details.sheets if item.name == sheet), None)
    if match is None:
        raise TaskError("找不到所选工作表，请重新打开文件。")

    workbook = _open_workbook(source, data_only=True)
    try:
        worksheet = workbook[sheet]
        rows = 0

        def write(stream) -> None:
            nonlocal rows
            wrapper = TextIOWrapper(stream, encoding="utf-8-sig", newline="")
            writer = csv.writer(wrapper)
            try:
                for row in worksheet.iter_rows(values_only=True):
                    if cancellation.is_set():
                        raise TaskCancelled
                    writer.writerow([_cell_text(value) for value in row])
                    rows += 1
                if cancellation.is_set():
                    raise TaskCancelled
            finally:
                if not wrapper.closed:
                    wrapper.flush()
                    wrapper.detach()

        try:
            output = write_output(
                destination, _output_name(source.stem, sheet), cancellation, write
            )
        except OSError as error:
            if error.errno == errno.ENOSPC:
                raise TaskError("磁盘空间不足，请释放空间后重试。") from error
            raise TaskError("无法保存 CSV。请检查文件夹权限或更换保存位置。") from error
        if rows != match.rows:
            output.unlink(missing_ok=True)
            raise TaskError("导出的行数与原表不一致，请重新打开文件后重试。")
        return CsvResult(output, sheet, rows, match.missing_cache)
    finally:
        workbook.close()
