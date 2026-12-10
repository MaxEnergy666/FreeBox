from functools import partial
from pathlib import Path
from threading import Event

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from freebox.core.task_manager import BatchTask, OperationTask, TaskResult
from freebox.tools.file.excel_to_csv import (
    EXCEL_TO_CSV_TOOL,
    CsvResult,
    WorkbookInfo,
    convert_sheet,
    inspect_workbook,
)
from freebox.ui.preferences import preferred_output
from freebox.ui.widgets import button, icon_badge, label, tool_badge


class ExcelToCsvPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.source: Path | None = None
        self.info: WorkbookInfo | None = None
        self.destination: Path | None = None
        self.results: list[CsvResult] = []
        self.completed = 0
        self.total = 0
        self.exported_rows = 0
        self.task: OperationTask[WorkbookInfo] | BatchTask[CsvResult] | None = None
        self.closing = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 24, 34, 28)
        layout.setSpacing(14)

        heading = QHBoxLayout()
        heading.setSpacing(14)
        heading.addWidget(tool_badge(EXCEL_TO_CSV_TOOL, 56))
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label(self.tr(EXCEL_TO_CSV_TOOL.title), "PageTitle"))
        titles.addWidget(label(self.tr(EXCEL_TO_CSV_TOOL.description), "Muted"))
        heading.addLayout(titles, 1)
        layout.addLayout(heading)

        source_panel = QFrame(objectName="Panel")
        source_layout = QHBoxLayout(source_panel)
        source_layout.setContentsMargins(18, 14, 18, 14)
        source_layout.setSpacing(14)
        source_layout.addWidget(icon_badge("upload", 42))
        source_text = QVBoxLayout()
        source_text.setSpacing(3)
        self.source_name = label(self.tr("请选择一份 .xlsx 文件"), "SectionTitle")
        self.source_details = label("", "Muted")
        self.source_details.setWordWrap(True)
        source_text.addWidget(self.source_name)
        source_text.addWidget(self.source_details)
        source_layout.addLayout(source_text, 1)
        self.choose = button(self.tr("选择文件"))
        self.choose.clicked.connect(self.choose_file)
        source_layout.addWidget(self.choose)
        layout.addWidget(source_panel)

        sheet_panel = QFrame(objectName="Panel")
        sheet_layout = QVBoxLayout(sheet_panel)
        sheet_layout.setContentsMargins(16, 12, 16, 12)
        sheet_layout.setSpacing(7)
        sheet_layout.addWidget(label(self.tr("选择要导出的工作表"), "SectionTitle"))
        self.sheets = QListWidget()
        self.sheets.setObjectName("FileList")
        self.sheets.setAccessibleName(self.tr("工作表列表"))
        sheet_layout.addWidget(self.sheets)
        self.sheet_hint = label(self.tr("每张工作表会生成一个 CSV 文件。"), "Muted")
        self.sheet_hint.setWordWrap(True)
        sheet_layout.addWidget(self.sheet_hint)
        layout.addWidget(sheet_panel, 1)

        target = QFrame(objectName="Panel")
        target_row = QHBoxLayout(target)
        target_row.setContentsMargins(14, 9, 14, 9)
        target_row.addWidget(label(self.tr("保存到"), "SectionTitle"))
        self.output_location = QLineEdit()
        self.output_location.setReadOnly(True)
        self.output_location.setAccessibleName(self.tr("保存位置"))
        target_row.addWidget(self.output_location, 1)
        self.change_output = button(self.tr("选择位置"))
        self.change_output.clicked.connect(self.choose_output)
        target_row.addWidget(self.change_output)
        layout.addWidget(target)

        results_panel = QFrame(objectName="Panel")
        results_layout = QVBoxLayout(results_panel)
        results_layout.setContentsMargins(16, 12, 16, 12)
        results_layout.setSpacing(7)
        results_layout.addWidget(label(self.tr("导出结果"), "SectionTitle"))
        self.results_list = QListWidget()
        self.results_list.setObjectName("FileList")
        self.results_list.setAccessibleName(self.tr("导出结果列表"))
        results_layout.addWidget(self.results_list)
        layout.addWidget(results_panel)

        self.progress = QProgressBar()
        self.progress.setFixedHeight(5)
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress)
        footer = QHBoxLayout()
        self.summary = label("", "SectionTitle")
        self.summary.setWordWrap(True)
        footer.addWidget(self.summary, 1)
        self.cancel = button(self.tr("取消"))
        self.cancel.clicked.connect(self.cancel_conversion)
        footer.addWidget(self.cancel)
        self.start = button(self.tr("开始导出"), "Primary")
        self.start.clicked.connect(self.start_processing)
        footer.addWidget(self.start)
        layout.addLayout(footer)

        result_row = QHBoxLayout()
        result_row.addStretch()
        self.open_file = button(self.tr("打开 CSV"), "Quiet")
        self.open_file.clicked.connect(partial(self.open_result, False))
        result_row.addWidget(self.open_file)
        self.open_folder = button(self.tr("打开文件夹"), "Quiet")
        self.open_folder.clicked.connect(partial(self.open_result, True))
        result_row.addWidget(self.open_folder)
        layout.addLayout(result_row)

        shortcut = QShortcut(QKeySequence.StandardKey.Open, self)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self.choose_file)
        self.refresh_controls()

    def choose_file(self) -> None:
        if self.task is not None:
            return
        filename, _ = QFileDialog.getOpenFileName(
            self,
            self.tr("选择 Excel 文件"),
            str(self.source.parent) if self.source else "",
            self.tr("Excel 工作簿 (*.xlsx)"),
        )
        if filename:
            self.add_file(Path(filename))

    def add_file(self, path: Path) -> None:
        self.source = path.absolute()
        self.info = None
        self.destination = None
        self.results = []
        self.sheets.clear()
        self.results_list.clear()
        self.source_name.setText(self.source.name)
        self.source_name.setToolTip(str(self.source))
        self.source_details.setText(self.tr("正在读取工作表…"))
        self.summary.setText(self.tr("正在读取 Excel…"))
        source = self.source
        self.task = OperationTask(
            lambda cancellation, progress: inspect_workbook(source, cancellation), self
        )
        self.task.result_ready.connect(self.show_inspection)
        self.task.finished.connect(self.finish_task)
        self.start_task()

    def show_inspection(self, result: TaskResult[WorkbookInfo]) -> None:
        self.info = result.output
        self.sheets.clear()
        if self.info is None:
            self.source_details.setText("")
            self.summary.setText(result.error or self.tr("已取消读取"))
            self.refresh_controls()
            return
        for sheet in self.info.sheets:
            item = QListWidgetItem(
                self.tr("{} · {} 行 × {} 列").format(sheet.name, sheet.rows, sheet.columns)
            )
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            if sheet.missing_cache:
                item.setToolTip(self.tr("{} 个公式没有可导出的缓存值").format(sheet.missing_cache))
            self.sheets.addItem(item)
        details = self.tr("共 {} 张工作表").format(len(self.info.sheets))
        if self.info.missing_cache:
            details += self.tr("；{} 个公式没有缓存值，将以空白导出").format(
                self.info.missing_cache
            )
        self.source_details.setText(details)
        self.summary.setText(self.tr("请选择工作表后导出 CSV。"))
        self.refresh_controls()

    def choose_output(self) -> None:
        if self.task is not None:
            return
        default = self.destination or preferred_output(
            self, self.source.parent if self.source else Path.home() / "Desktop"
        )
        chosen = QFileDialog.getExistingDirectory(self, self.tr("选择保存文件夹"), str(default))
        if chosen:
            self.destination = Path(chosen)
            self.refresh_controls()

    def selected_sheets(self) -> list[str]:
        if self.info is None:
            return []
        return [
            self.info.sheets[index].name
            for index in range(self.sheets.count())
            if self.sheets.item(index).checkState() == Qt.CheckState.Checked
        ]

    def start_processing(self) -> None:
        if self.task is not None or self.source is None or self.info is None:
            return
        selected = self.selected_sheets()
        if not selected:
            self.summary.setText(self.tr("请至少选择一张工作表。"))
            return
        destination = self.destination or preferred_output(self, self.source.parent)
        source, info = self.source, self.info

        def convert(sheet: str, cancellation: Event) -> CsvResult:
            return convert_sheet(source, sheet, destination, cancellation, info)

        self.results = []
        self.results_list.clear()
        self.completed = 0
        self.exported_rows = 0
        self.total = len(selected)
        self.summary.setText(self.tr("正在导出 CSV…"))
        self.task = BatchTask(tuple(selected), convert, self)
        self.task.file_started.connect(self.show_current_sheet)
        self.task.file_finished.connect(self.show_conversion_result)
        self.task.finished.connect(self.finish_task)
        self.start_task()

    def start_task(self) -> None:
        self.progress.setRange(0, 0)
        self.cancel.setEnabled(True)
        self.refresh_controls()
        self.task.start()

    def cancel_conversion(self) -> None:
        if self.task is not None:
            self.task.cancel()
            self.cancel.setEnabled(False)
            self.summary.setText(self.tr("正在取消…"))

    def show_current_sheet(self, sheet: str) -> None:
        if self.task is not None and not self.task.cancellation.is_set():
            self.summary.setText(self.tr("正在导出 · {}").format(sheet))

    def show_conversion_result(self, sheet: str, result: TaskResult[CsvResult]) -> None:
        if self.task is None:
            return
        self.completed += 1
        if isinstance(self.task, BatchTask):
            self.progress.setRange(0, self.total)
            self.progress.setValue(self.completed)
        if result.output is not None:
            item = QListWidgetItem(self.tr("{} → {}").format(sheet, result.output.path.name))
            self.results_list.addItem(item)
            self.results.append(result.output)
            self.exported_rows += result.output.rows
            note = ""
            if result.output.missing_cache:
                note = self.tr("；{} 个公式以空白导出").format(result.output.missing_cache)
            self.summary.setText(
                self.tr("已完成 {}/{} · 共 {} 行{}").format(
                    self.completed, self.total, self.exported_rows, note
                )
            )
        elif self.completed == self.total:
            self.summary.setText(result.error or self.tr("已取消"))
        else:
            self.summary.setText(
                self.tr("已完成 {}/{} · {}：{}").format(
                    self.completed, self.total, sheet, result.error or self.tr("已取消")
                )
            )

    def finish_task(self) -> None:
        task, self.task = self.task, None
        task.deleteLater()
        self.refresh_controls()
        if self.closing:
            self.window().close()

    def refresh_controls(self) -> None:
        active = self.task is not None
        directory = self.destination or preferred_output(
            self, self.source.parent if self.source else Path.home() / "Desktop"
        )
        self.output_location.setText(str(directory))
        self.output_location.setToolTip(str(directory))
        self.choose.setEnabled(not active)
        self.change_output.setEnabled(not active)
        self.start.setEnabled(not active and self.info is not None and self.sheets.count() > 0)
        self.cancel.setVisible(active)
        self.progress.setVisible(active)
        self.open_file.setVisible(not active and bool(self.results))
        self.open_folder.setVisible(not active and bool(self.results))

    def open_result(self, folder: bool) -> None:
        if not self.results:
            return
        current = self.results_list.currentRow()
        result = self.results[current] if 0 <= current < len(self.results) else self.results[0]
        path = result.path.parent if folder else result.path
        if not path.exists() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.summary.setText(self.tr("无法打开。文件可能已被移动，或系统没有可用的打开方式。"))
