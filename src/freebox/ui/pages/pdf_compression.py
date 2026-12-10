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
    QVBoxLayout,
    QWidget,
)

from freebox.core.task_manager import BatchTask, OperationTask, TaskResult
from freebox.tools.pdf.compression import (
    PDF_COMPRESS_TOOL,
    PdfCompressionLevel,
    PdfCompressionResult,
    compress_pdf,
)
from freebox.tools.pdf.source import PdfInfo, inspect_pdf
from freebox.ui.preferences import preferred_output
from freebox.ui.widgets import DropArea, button, icon_badge, label, tool_badge


class PdfCompressionPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.source: Path | None = None
        self.info: PdfInfo | None = None
        self.destination: Path | None = None
        self.result: PdfCompressionResult | None = None
        self.task: BatchTask[PdfInfo] | OperationTask[PdfCompressionResult] | None = None
        self.closing = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 24, 34, 28)
        layout.setSpacing(14)

        heading = QHBoxLayout()
        heading.setSpacing(14)
        heading.addWidget(tool_badge(PDF_COMPRESS_TOOL, 56))
        titles = QVBoxLayout()
        titles.addWidget(label(self.tr(PDF_COMPRESS_TOOL.title), "PageTitle"))
        titles.addWidget(label(self.tr(PDF_COMPRESS_TOOL.description), "Muted"))
        heading.addLayout(titles, 1)
        layout.addLayout(heading)

        self.drop = DropArea()
        self.drop.files_dropped.connect(self.add_files)
        drop = QHBoxLayout(self.drop)
        drop.setContentsMargins(20, 17, 20, 17)
        drop.addWidget(icon_badge("upload", 46))
        source_text = QVBoxLayout()
        self.source_name = label(self.tr("拖入一份 PDF 文件"), "SectionTitle")
        self.source_name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        source_text.addWidget(self.source_name)
        self.source_details = label("", "Muted")
        source_text.addWidget(self.source_details)
        drop.addLayout(source_text, 1)
        self.choose = button(self.tr("选择文件"))
        self.choose.clicked.connect(self.choose_file)
        drop.addWidget(self.choose)
        layout.addWidget(self.drop)

        self.options = QFrame(objectName="Panel")
        option_layout = QVBoxLayout(self.options)
        option_layout.setContentsMargins(14, 12, 14, 12)
        mode_row = QHBoxLayout()
        mode_label = label(self.tr("压缩程度"), "SectionTitle")
        mode_row.addWidget(mode_label)
        self.mode = QComboBox()
        self.mode.setAccessibleName(self.tr("压缩程度"))
        self.mode.setMinimumHeight(34)
        mode_label.setBuddy(self.mode)
        for level, title in (
            (PdfCompressionLevel.LOSSLESS, self.tr("轻度（无损）")),
            (PdfCompressionLevel.BALANCED, self.tr("均衡")),
            (PdfCompressionLevel.SMALL, self.tr("较小文件")),
        ):
            self.mode.addItem(title, level)
        mode_row.addWidget(self.mode, 1)
        option_layout.addLayout(mode_row)
        self.hint = label("", "Muted")
        self.hint.setWordWrap(True)
        option_layout.addWidget(self.hint)
        layout.addWidget(self.options)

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

        self.metrics = label("", "Muted")
        self.metrics.setWordWrap(True)
        layout.addWidget(self.metrics)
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
        self.start = button(self.tr("开始压缩"), "Primary")
        self.start.clicked.connect(self.start_processing)
        footer.addWidget(self.start)
        layout.addLayout(footer)

        actions = QHBoxLayout()
        actions.addStretch()
        self.open_file = button(self.tr("打开 PDF"), "Quiet")
        self.open_file.clicked.connect(partial(self.open_result, False))
        actions.addWidget(self.open_file)
        self.open_folder = button(self.tr("打开文件夹"), "Quiet")
        self.open_folder.clicked.connect(partial(self.open_result, True))
        actions.addWidget(self.open_folder)
        layout.addLayout(actions)

        shortcut = QShortcut(QKeySequence.StandardKey.Open, self)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self.choose_file)
        self.mode.currentIndexChanged.connect(self.options_changed)
        self.options_changed()

    def choose_file(self) -> None:
        if self.task is None:
            default = str(self.source.parent) if self.source else ""
            path, _ = QFileDialog.getOpenFileName(
                self, self.tr("选择 PDF 文件"), default, self.tr("PDF 文件 (*.pdf)")
            )
            if path:
                self.add_files([path])

    def add_files(self, paths: list[str]) -> None:
        if self.task is not None or not paths:
            return
        if len(paths) != 1:
            self.summary.setText(self.tr("请一次选择一份 PDF。"))
            return
        self.source = Path(paths[0]).absolute()
        self.info = None
        self.result = None
        self.source_name.setText(self.source.name)
        self.source_name.setToolTip(str(self.source))
        self.source_details.clear()
        self.metrics.clear()
        self.summary.setText(self.tr("正在读取 PDF…"))
        self.progress.setRange(0, 0)
        self.task = BatchTask((self.source,), inspect_pdf, self)
        self.task.file_finished.connect(self.show_inspection)
        self.start_task()

    def show_inspection(self, source: Path, result: TaskResult[PdfInfo]) -> None:
        self.info = result.output
        if self.info is None:
            self.summary.setText(result.error or self.tr("已取消读取。"))
            return
        self.source_details.setText(
            self.tr("{} 页 · {:,} 字节").format(self.info.pages, self.info.size)
        )
        self.summary.setText(self.tr("选好压缩程度后即可开始。"))

    def choose_output(self) -> None:
        directory = self.destination or preferred_output(
            self, self.source.parent if self.source else Path.home()
        )
        chosen = QFileDialog.getExistingDirectory(self, self.tr("选择保存文件夹"), str(directory))
        if chosen:
            self.destination = Path(chosen)
            self.options_changed()

    def options_changed(self) -> None:
        hints = {
            PdfCompressionLevel.LOSSLESS: self.tr("保留原有画质，适合文字文档。压缩幅度可能较小。"),
            PdfCompressionLevel.BALANCED: self.tr(
                "降低部分内嵌图像的画质和分辨率，适合大多数扫描件。文字仍可选中。"
            ),
            PdfCompressionLevel.SMALL: self.tr(
                "进一步降低部分内嵌图像的画质和分辨率。扫描小字可能变模糊。"
            ),
        }
        self.hint.setText(hints[self.mode.currentData()])
        self.result = None
        self.metrics.clear()
        if self.info is not None:
            self.summary.setText(self.tr("选好压缩程度后即可开始。"))
        self.refresh_controls()

    def start_processing(self) -> None:
        if self.task is not None or self.source is None or self.info is None:
            return
        destination = self.destination or preferred_output(self, self.source.parent)
        self.result = None
        self.metrics.clear()
        self.summary.setText(self.tr("正在准备压缩…"))
        self.progress.setRange(0, self.info.pages + 1)
        self.progress.setValue(0)
        self.task = OperationTask(
            partial(compress_pdf, self.source, destination, self.mode.currentData()), self
        )
        self.task.progress.connect(self.show_progress)
        self.task.result_ready.connect(self.show_result)
        self.start_task()

    def show_progress(self, source: Path, completed: int, total: int) -> None:
        if self.task is None or self.task.cancellation.is_set():
            return
        self.progress.setRange(0, total + 1)
        self.progress.setValue(completed)
        self.summary.setText(
            self.tr("正在保存并核对结果…")
            if completed == total
            else self.tr("正在处理 · 已检查 {}/{} 页").format(completed, total)
        )

    def show_result(self, result: TaskResult[PdfCompressionResult]) -> None:
        self.result = result.output
        if self.result is None:
            self.summary.setText(result.error or self.tr("已取消压缩，未生成文件。"))
            return
        before, after = self.result.original_size, self.result.compressed_size
        self.metrics.setText(self.tr("原文件 {:,} 字节 · 试压后 {:,} 字节").format(before, after))
        if self.result.path is None:
            self.summary.setText(self.tr("文件体积未减小，未生成新文件。"))
            return
        self.metrics.setText(
            self.tr("压缩前 {:,} 字节 · 压缩后 {:,} 字节 · 减少 {:.1%}").format(
                before, after, (before - after) / before
            )
        )
        self.progress.setValue(self.progress.maximum())
        self.summary.setText(self.tr("已保存压缩文件 · {} 页").format(self.result.pages))

    def start_task(self) -> None:
        self.cancel.setEnabled(True)
        self.refresh_controls()
        self.task.finished.connect(self.finish_task)
        self.task.start()

    def cancel_conversion(self) -> None:
        if self.task is not None:
            self.task.cancel()
            self.cancel.setEnabled(False)
            self.summary.setText(self.tr("正在取消…"))

    def finish_task(self) -> None:
        task, self.task = self.task, None
        task.deleteLater()
        self.refresh_controls()
        if self.closing:
            self.window().close()

    def refresh_controls(self) -> None:
        active = self.task is not None
        directory = self.destination or preferred_output(
            self, self.source.parent if self.source else None
        )
        location = str(directory) if directory is not None else ""
        self.output_location.setText(location)
        self.output_location.setCursorPosition(0)
        self.output_location.setToolTip(location)
        self.source_details.setVisible(bool(self.source_details.text()))
        self.drop.setEnabled(not active)
        self.options.setEnabled(not active)
        self.change_output.setEnabled(not active)
        self.start.setEnabled(not active and self.info is not None)
        self.cancel.setVisible(active)
        self.progress.setVisible(active)
        self.metrics.setVisible(bool(self.metrics.text()))
        saved = not active and self.result is not None and self.result.path is not None
        self.open_file.setVisible(saved)
        self.open_folder.setVisible(saved)

    def open_result(self, folder: bool) -> None:
        if self.result is not None and self.result.path is not None:
            path = self.result.path.parent if folder else self.result.path
            if not path.exists() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                self.summary.setText(self.tr("无法打开，请检查文件是否已移动。"))
