from functools import partial
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QProgressBar,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from freebox.core.task_manager import BatchTask, OperationTask, TaskResult
from freebox.tools.pdf.pages import (
    PAGES_TOOL,
    PageMode,
    PageResult,
    PageSelection,
    process_pdf_pages,
)
from freebox.tools.pdf.source import PdfInfo, inspect_pdf
from freebox.ui.preferences import preferred_output
from freebox.ui.widgets import DropArea, button, icon_badge, label, tool_badge


class PdfPagesPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.source: Path | None = None
        self.info: PdfInfo | None = None
        self.destination: Path | None = None
        self.result: PageResult | None = None
        self.task: BatchTask[PdfInfo] | OperationTask[PageResult] | None = None
        self.closing = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 24, 34, 28)
        layout.setSpacing(14)

        heading = QHBoxLayout()
        heading.setSpacing(14)
        heading.addWidget(tool_badge(PAGES_TOOL, 56))
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label(self.tr(PAGES_TOOL.title), "PageTitle"))
        titles.addWidget(label(self.tr(PAGES_TOOL.description), "Muted"))
        heading.addLayout(titles, 1)
        layout.addLayout(heading)

        self.drop = DropArea()
        drop = QHBoxLayout(self.drop)
        drop.setContentsMargins(20, 17, 20, 17)
        drop.setSpacing(14)
        drop.addWidget(icon_badge("upload", 46))
        source_text = QVBoxLayout()
        source_text.setSpacing(3)
        self.source_name = label(self.tr("拖入一份 PDF 文件"), "SectionTitle")
        self.source_name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        source_text.addWidget(self.source_name)
        self.source_details = label("", "Muted")
        self.source_details.hide()
        source_text.addWidget(self.source_details)
        drop.addLayout(source_text, 1)
        self.choose = button(self.tr("选择文件"))
        self.choose.clicked.connect(self.choose_file)
        drop.addWidget(self.choose)
        self.drop.files_dropped.connect(self.add_files)
        layout.addWidget(self.drop)

        options = QFrame(objectName="Panel")
        option_layout = QVBoxLayout(options)
        option_layout.setContentsMargins(14, 12, 14, 12)
        option_layout.setSpacing(10)

        mode_row = QHBoxLayout()
        mode_label = label(self.tr("处理方式"), "SectionTitle")
        mode_row.addWidget(mode_label)
        self.mode = QComboBox()
        self.mode.setAccessibleName(self.tr("处理方式"))
        self.mode.setMinimumHeight(34)
        mode_label.setBuddy(self.mode)
        for mode, title in (
            (PageMode.INDIVIDUAL, self.tr("每页拆成一份 PDF")),
            (PageMode.FIXED, self.tr("按固定页数拆分")),
            (PageMode.RANGES, self.tr("按指定范围拆分")),
            (PageMode.EXTRACT, self.tr("提取到一份 PDF")),
        ):
            self.mode.addItem(title, mode)
        mode_row.addWidget(self.mode, 1)
        option_layout.addLayout(mode_row)

        self.fixed_options = QWidget()
        fixed_row = QHBoxLayout(self.fixed_options)
        fixed_row.setContentsMargins(0, 0, 0, 0)
        fixed_label = label(self.tr("每份页数"), "SectionTitle")
        fixed_row.addWidget(fixed_label)
        self.group_size = QSpinBox()
        self.group_size.setAccessibleName(self.tr("每份页数"))
        self.group_size.setRange(1, 1)
        self.group_size.setMinimumWidth(84)
        self.group_size.setMinimumHeight(34)
        fixed_label.setBuddy(self.group_size)
        fixed_row.addWidget(self.group_size)
        fixed_row.addWidget(label(self.tr("剩余页面单独保存为一份。"), "Muted"), 1)
        option_layout.addWidget(self.fixed_options)

        self.range_options = QWidget()
        range_layout = QVBoxLayout(self.range_options)
        range_layout.setContentsMargins(0, 0, 0, 0)
        range_layout.setSpacing(5)
        range_row = QHBoxLayout()
        range_label = label(self.tr("选择页码"), "SectionTitle")
        range_row.addWidget(range_label)
        self.ranges = QLineEdit()
        self.ranges.setAccessibleName(self.tr("选择页码"))
        self.ranges.setPlaceholderText(self.tr("例如 1-3,5,8-10"))
        self.ranges.setClearButtonEnabled(True)
        range_label.setBuddy(self.ranges)
        range_row.addWidget(self.ranges, 1)
        range_layout.addLayout(range_row)
        self.range_hint = label("", "Muted")
        self.range_hint.setWordWrap(True)
        range_layout.addWidget(self.range_hint)
        option_layout.addWidget(self.range_options)
        layout.addWidget(options)

        target = QFrame(objectName="Panel")
        target_row = QHBoxLayout(target)
        target_row.setContentsMargins(14, 9, 14, 9)
        target_row.addWidget(label(self.tr("保存到"), "SectionTitle"))
        self.output_location = QLineEdit()
        self.output_location.setReadOnly(True)
        self.output_location.setAccessibleName(self.tr("保存位置"))
        self.output_location.setPlaceholderText(self.tr("原 PDF 所在的文件夹"))
        target_row.addWidget(self.output_location, 1)
        self.change_output = button(self.tr("选择位置"))
        self.change_output.clicked.connect(self.choose_output)
        target_row.addWidget(self.change_output)
        layout.addWidget(target)
        layout.addStretch()

        self.progress = QProgressBar()
        self.progress.setFixedHeight(5)
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress)
        footer = QHBoxLayout()
        self.summary = label(self.tr("请选择一份 PDF"), "SectionTitle")
        self.summary.setWordWrap(True)
        footer.addWidget(self.summary, 1)
        self.cancel = button(self.tr("取消"))
        self.cancel.clicked.connect(self.cancel_conversion)
        footer.addWidget(self.cancel)
        self.start = button("", "Primary")
        self.start.clicked.connect(self.start_processing)
        footer.addWidget(self.start)
        layout.addLayout(footer)

        result_row = QHBoxLayout()
        result_row.addStretch()
        self.open_file = button(self.tr("打开 PDF"), "Quiet")
        self.open_file.clicked.connect(partial(self.open_result, False))
        result_row.addWidget(self.open_file)
        self.open_folder = button(self.tr("打开文件夹"), "Quiet")
        self.open_folder.clicked.connect(partial(self.open_result, True))
        result_row.addWidget(self.open_folder)
        layout.addLayout(result_row)

        shortcut = QShortcut(QKeySequence.StandardKey.Open, self)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self.choose_file)
        self.mode.currentIndexChanged.connect(self.clear_result)
        self.ranges.textChanged.connect(self.clear_result)
        self.group_size.valueChanged.connect(self.clear_result)
        self.refresh_controls()

    def choose_file(self) -> None:
        if self.task is None:
            directory = str(self.source.parent) if self.source is not None else ""
            filename, _ = QFileDialog.getOpenFileName(
                self, self.tr("选择 PDF 文件"), directory, self.tr("PDF 文件 (*.pdf)")
            )
            if filename:
                self.add_files([filename])

    def add_files(self, filenames: list[str]) -> None:
        if self.task is not None or not filenames:
            return
        if len(filenames) != 1:
            self.summary.setText(self.tr("请一次选择一份 PDF。"))
            return
        self.source = Path(filenames[0]).absolute()
        self.info = None
        self.result = None
        self.source_name.setText(self.source.name)
        self.source_name.setToolTip(str(self.source))
        self.source_details.hide()
        self.summary.setText(self.tr("正在读取 PDF…"))
        self.task = BatchTask((self.source,), inspect_pdf, self)
        self.task.file_finished.connect(self.show_inspection)
        self.task.finished.connect(self.finish_task)
        self.start_task()

    def show_inspection(self, source: Path, result: TaskResult[PdfInfo]) -> None:
        self.info = result.output
        if self.info is not None:
            self.group_size.setMaximum(self.info.pages)
            self.source_details.setText(self.tr("共 {} 页").format(self.info.pages))
            self.source_details.show()
            self.summary.clear()
        else:
            self.summary.setText(result.error or self.tr("已取消读取"))

    def choose_output(self) -> None:
        directory = self.destination or preferred_output(
            self, self.source.parent if self.source else Path.home()
        )
        chosen = QFileDialog.getExistingDirectory(self, self.tr("选择保存文件夹"), str(directory))
        if chosen:
            self.destination = Path(chosen)
            self.clear_result()

    def start_processing(self) -> None:
        if self.task is not None or self.source is None or self.info is None:
            return
        selection = PageSelection(
            self.mode.currentData(), group_size=self.group_size.value(), ranges=self.ranges.text()
        )
        destination = self.destination or preferred_output(self, self.source.parent)
        self.result = None
        self.summary.setText(self.tr("正在处理 PDF…"))
        self.task = OperationTask(
            partial(process_pdf_pages, self.source, destination, selection), self
        )
        self.task.progress.connect(self.show_progress)
        self.task.result_ready.connect(self.show_result)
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

    def show_progress(self, source: Path, completed: int, total: int) -> None:
        if self.task is not None and not self.task.cancellation.is_set():
            self.progress.setRange(0, total)
            self.progress.setValue(completed)
            self.summary.setText(self.tr("正在处理 · 已写入 {}/{} 份").format(completed, total))

    def show_result(self, result: TaskResult[PageResult]) -> None:
        self.result = result.output
        if self.result is not None:
            self.summary.setText(
                self.tr("已保存 · {} 份 PDF，共 {} 页").format(
                    len(self.result.paths), self.result.pages
                )
            )
        else:
            self.summary.setText(result.error or self.tr("已取消处理"))

    def finish_task(self) -> None:
        task, self.task = self.task, None
        task.deleteLater()
        self.refresh_controls()
        if self.closing:
            self.window().close()

    def clear_result(self) -> None:
        self.result = None
        if self.info is not None:
            self.summary.clear()
        self.refresh_controls()

    def refresh_controls(self) -> None:
        active = self.task is not None
        mode = self.mode.currentData()
        extract = mode == PageMode.EXTRACT
        self.fixed_options.setVisible(mode == PageMode.FIXED)
        self.range_options.setVisible(mode in (PageMode.RANGES, PageMode.EXTRACT))
        self.range_hint.setText(
            self.tr("按输入顺序将所选页面合成一份 PDF。")
            if extract
            else self.tr("用逗号分隔，每个页码或范围单独保存为一份。")
        )
        self.drop.setEnabled(not active)
        self.mode.setEnabled(not active)
        self.group_size.setEnabled(not active and self.info is not None)
        self.ranges.setEnabled(not active)
        self.change_output.setEnabled(not active)
        directory = self.destination or preferred_output(
            self, self.source.parent if self.source else None
        )
        location = str(directory) if directory is not None else ""
        self.output_location.setText(location)
        self.output_location.setCursorPosition(0)
        self.output_location.setToolTip(location)
        self.start.setText(self.tr("开始提取") if extract else self.tr("开始拆分"))
        self.start.setEnabled(not active and self.info is not None)
        self.cancel.setVisible(active)
        self.progress.setVisible(active)
        self.open_file.setVisible(
            not active and self.result is not None and len(self.result.paths) == 1
        )
        self.open_folder.setVisible(not active and self.result is not None)

    def open_result(self, folder: bool) -> None:
        if self.result is None:
            return
        first = self.result.paths[0]
        path = first.parent if folder else first
        if not path.exists() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.summary.setText(self.tr("无法打开。文件可能已被移动，或系统没有可用的打开方式。"))
