from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from freebox.core.errors import TaskError
from freebox.core.task_manager import OperationTask, TaskResult
from freebox.tools.image.ocr import OCR_TOOL, recognize_text, save_text
from freebox.tools.image.processing import IMAGE_SUFFIXES
from freebox.ui.preferences import preferred_output
from freebox.ui.widgets import DropArea, button, label, tool_badge


class OcrPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.source: Path | None = None
        self.task: OperationTask[str] | None = None
        self.closing = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 24, 34, 28)
        layout.setSpacing(14)
        heading = QHBoxLayout()
        heading.setSpacing(14)
        heading.addWidget(tool_badge(OCR_TOOL, 56))
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label(self.tr(OCR_TOOL.title), "PageTitle"))
        titles.addWidget(label(self.tr(OCR_TOOL.description), "Muted"))
        heading.addLayout(titles, 1)
        layout.addLayout(heading)

        self.drop_area = DropArea()
        self.drop_area.files_dropped.connect(self.set_source)
        drop = QVBoxLayout(self.drop_area)
        drop.setContentsMargins(14, 12, 14, 12)
        drop.setSpacing(8)
        drop.addWidget(label(self.tr("选择或拖入一张图片"), "SectionTitle"))
        source_row = QHBoxLayout()
        self.source_name = QLineEdit()
        self.source_name.setAccessibleName(self.tr("原图路径"))
        self.source_name.setPlaceholderText(self.tr("JPG、JPEG、PNG、WebP 或 BMP"))
        self.source_name.setReadOnly(True)
        source_row.addWidget(self.source_name, 1)
        self.choose_image = button(self.tr("选择图片"))
        self.choose_image.clicked.connect(self.pick_image)
        source_row.addWidget(self.choose_image)
        drop.addLayout(source_row)
        layout.addWidget(self.drop_area)

        result_row = QHBoxLayout()
        result_row.addWidget(label(self.tr("识别结果"), "SectionTitle"), 1)
        self.copy_all = button(self.tr("复制全文"))
        self.copy_all.clicked.connect(self.copy_text)
        result_row.addWidget(self.copy_all)
        self.save = button(self.tr("保存为 TXT"))
        self.save.clicked.connect(self.export_text)
        result_row.addWidget(self.save)
        layout.addLayout(result_row)
        self.result = QPlainTextEdit()
        self.result.setTabChangesFocus(True)
        self.result.setAccessibleName(self.tr("识别结果"))
        self.result.setReadOnly(True)
        self.result.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        self.result.setPlaceholderText(self.tr("识别完成后，可以选中并复制需要的文字。"))
        layout.addWidget(self.result, 1)

        self.progress = QProgressBar()
        self.progress.setFixedHeight(5)
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress)
        footer = QHBoxLayout()
        self.summary = label("", "SectionTitle")
        self.summary.setWordWrap(True)
        footer.addWidget(self.summary, 1)
        self.cancel = button(self.tr("取消"))
        self.cancel.clicked.connect(self.cancel_conversion)
        footer.addWidget(self.cancel)
        self.start = button(self.tr("开始识别"), "Primary")
        self.start.clicked.connect(self.start_recognition)
        footer.addWidget(self.start)
        layout.addLayout(footer)
        self.refresh_controls()

    def pick_image(self) -> None:
        filters = " ".join(f"*{suffix}" for suffix in IMAGE_SUFFIXES)
        folder = self.source.parent if self.source else Path.home()
        chosen, _ = QFileDialog.getOpenFileName(
            self, self.tr("选择要识别的图片"), str(folder), self.tr("图片 ({})").format(filters)
        )
        if chosen:
            self.set_source([chosen])

    def set_source(self, paths: list[str]) -> None:
        if self.task is not None:
            return
        if len(paths) != 1 or Path(paths[0]).suffix.lower() not in IMAGE_SUFFIXES:
            self.summary.setText(self.tr("请选择一张 JPG、JPEG、PNG、WebP 或 BMP 图片。"))
            return
        self.source = Path(paths[0])
        self.source_name.setText(str(self.source))
        self.source_name.setToolTip(str(self.source))
        self.result.clear()
        self.summary.clear()
        self.refresh_controls()

    def start_recognition(self) -> None:
        source = self.source
        if source is None or self.task is not None:
            return
        self.result.clear()
        self.summary.setText(self.tr("正在识别文字…"))
        self.task = OperationTask(
            lambda cancellation, _: recognize_text(source, cancellation), self
        )
        self.task.result_ready.connect(self.show_result)
        self.task.finished.connect(self.finish_task)
        self.cancel.setEnabled(True)
        self.refresh_controls()
        self.task.start()

    def cancel_conversion(self) -> None:
        if self.task is not None:
            self.task.cancel()
            self.cancel.setEnabled(False)
            self.summary.setText(self.tr("正在取消…"))

    def show_result(self, result: TaskResult[str]) -> None:
        if result.cancelled or self.task.cancellation.is_set():
            self.summary.setText(self.tr("已取消识别。"))
        elif result.error:
            self.summary.setText(result.error)
        elif result.output:
            self.result.setPlainText(result.output)
            self.summary.setText(self.tr("识别完成。"))
        else:
            self.summary.setText(self.tr("没有识别到文字。请试试清晰、文字较大的图片。"))

    def finish_task(self) -> None:
        task, self.task = self.task, None
        task.deleteLater()
        self.refresh_controls()
        if self.closing:
            self.window().close()

    def refresh_controls(self) -> None:
        active = self.task is not None
        can_export = not active and bool(self.result.toPlainText())
        self.drop_area.setEnabled(not active)
        self.start.setEnabled(not active and self.source is not None)
        self.cancel.setVisible(active)
        self.progress.setVisible(active)
        self.copy_all.setEnabled(can_export)
        self.save.setEnabled(can_export)

    def copy_text(self) -> None:
        text = self.result.toPlainText()
        if text:
            QApplication.clipboard().setText(text)
            self.summary.setText(self.tr("已复制全文。"))

    def export_text(self) -> None:
        text = self.result.toPlainText()
        if self.source is None or not text:
            return
        directory = preferred_output(self, self.source.parent)
        default = directory / f"{self.source.stem} - 识别文字.txt"
        chosen, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("保存识别文字"),
            str(default),
            self.tr("文本文件 (*.txt)"),
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not chosen:
            return
        target = Path(chosen)
        if target.suffix.lower() != ".txt":
            target = target.with_name(target.name + ".txt")
        try:
            saved = save_text(target, text)
        except TaskError as error:
            self.summary.setText(str(error))
        else:
            self.summary.setText(self.tr("已保存 · {}").format(saved))
