from functools import partial
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QImage, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from freebox.core.errors import TaskError
from freebox.core.task_manager import OperationTask, TaskResult
from freebox.tools.text.qrcode import (
    QRCODE_TOOL,
    QrcodeResult,
    create_qrcode,
    generate_qrcode,
)
from freebox.ui.preferences import preferred_output
from freebox.ui.widgets import button, label, tool_badge


class QrcodePage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.destination: Path | None = None
        self.result: QrcodeResult | None = None
        self.task: OperationTask[QrcodeResult] | None = None
        self.closing = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 24, 34, 28)
        layout.setSpacing(14)

        heading = QHBoxLayout()
        heading.setSpacing(14)
        heading.addWidget(tool_badge(QRCODE_TOOL, 56))
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label(self.tr(QRCODE_TOOL.title), "PageTitle"))
        titles.addWidget(label(self.tr(QRCODE_TOOL.description), "Muted"))
        heading.addLayout(titles, 1)
        layout.addLayout(heading)

        content = QHBoxLayout()
        content.setSpacing(18)
        form = QVBoxLayout()
        form.setSpacing(10)
        form.addWidget(label(self.tr("内容"), "SectionTitle"))
        self.content = QPlainTextEdit()
        self.content.setAccessibleName(self.tr("二维码内容"))
        self.content.setTabChangesFocus(True)
        self.content.setPlaceholderText(self.tr("输入文字或网址"))
        self.content.setMinimumHeight(108)
        self.content.textChanged.connect(self.clear_result)
        form.addWidget(self.content, 1)
        self.filename = QLineEdit("二维码.png")
        self.filename.setAccessibleName(self.tr("文件名"))
        self.filename.textChanged.connect(self.clear_result)
        form.addWidget(self.filename)
        form.addWidget(label(self.tr("可在设置中指定默认保存位置。"), "Muted"))
        content.addLayout(form, 1)

        preview_panel = QFrame(objectName="Panel")
        preview_layout = QVBoxLayout(preview_panel)
        preview_layout.setContentsMargins(18, 18, 18, 18)
        preview_layout.setSpacing(10)
        self.preview = label("", "Muted")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(240, 240)
        preview_layout.addWidget(self.preview, 1)
        self.preview_hint = label(self.tr("预览会随内容更新。"), "Muted")
        self.preview_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_layout.addWidget(self.preview_hint)
        content.addWidget(preview_panel)
        layout.addLayout(content, 1)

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
        self.start = button(self.tr("生成二维码"), "Primary")
        self.start.clicked.connect(self.start_processing)
        footer.addWidget(self.start)
        layout.addLayout(footer)

        result_row = QHBoxLayout()
        result_row.addStretch()
        self.open_file = button(self.tr("打开图片"), "Quiet")
        self.open_file.clicked.connect(partial(self.open_result, False))
        result_row.addWidget(self.open_file)
        self.open_folder = button(self.tr("打开文件夹"), "Quiet")
        self.open_folder.clicked.connect(partial(self.open_result, True))
        result_row.addWidget(self.open_folder)
        layout.addLayout(result_row)

        self.update_preview()
        self.refresh_controls()

    def update_preview(self) -> None:
        text = self.content.toPlainText()
        if not text.strip():
            self.preview.clear()
            self.preview_hint.setText(self.tr("输入内容后显示二维码预览。"))
            return
        try:
            image = create_qrcode(text).image
        except Exception:
            self.preview.clear()
            self.preview_hint.setText(self.tr("内容过长或无法编码，请修改后重试。"))
            return
        data = image.tobytes()
        qt_image = QImage(data, image.width, image.height, QImage.Format.Format_RGB888)
        self.preview.setPixmap(
            QPixmap.fromImage(qt_image).scaled(
                220,
                220,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.preview_hint.setText(self.tr("预览 · {} × {} 像素").format(image.width, image.height))

    def choose_output(self) -> None:
        directory = self.destination or preferred_output(self, Path.home() / "Desktop")
        chosen = QFileDialog.getExistingDirectory(self, self.tr("选择保存文件夹"), str(directory))
        if chosen:
            self.destination = Path(chosen)
            self.clear_result()

    def start_processing(self) -> None:
        if self.task is not None:
            return
        try:
            text = self.content.toPlainText().strip()
            if not text:
                self.summary.setText(self.tr("请先输入要生成二维码的文字或网址。"))
                return
            filename = self.filename.text().strip() or "二维码.png"
            destination = self.destination or preferred_output(self, Path.home() / "Desktop")
            if not destination.is_dir():
                self.summary.setText(self.tr("找不到保存文件夹，请重新选择。"))
                return
            create_qrcode(text)
        except TaskError as error:
            self.summary.setText(str(error))
            return
        except Exception:
            self.summary.setText(self.tr("内容过长或无法编码，请修改后重试。"))
            return

        def generate(cancellation, report_progress) -> QrcodeResult:
            return generate_qrcode(
                text,
                destination,
                cancellation,
                filename=filename,
                report_progress=lambda completed, total: report_progress(None, completed, total),
            )

        self.result = None
        self.summary.setText(self.tr("正在生成二维码…"))
        self.task = OperationTask(generate, self)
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

    def show_progress(self, source: object, completed: int, total: int) -> None:
        if self.task is not None and not self.task.cancellation.is_set():
            self.progress.setRange(0, total)
            self.progress.setValue(completed)
            self.summary.setText(self.tr("正在生成 · {}/{}").format(completed, total))

    def show_result(self, result: TaskResult[QrcodeResult]) -> None:
        self.result = result.output
        if self.result is not None:
            self.summary.setText(self.tr("已保存 · {}").format(self.result.path))
        else:
            self.summary.setText(result.error or self.tr("已取消生成"))

    def finish_task(self) -> None:
        task, self.task = self.task, None
        task.deleteLater()
        self.refresh_controls()
        if self.closing:
            self.window().close()

    def clear_result(self) -> None:
        self.result = None
        if self.sender() is self.content:
            self.update_preview()
        self.summary.clear()
        self.refresh_controls()

    def refresh_controls(self) -> None:
        active = self.task is not None
        directory = self.destination or preferred_output(self, Path.home() / "Desktop")
        self.output_location.setText(str(directory))
        self.output_location.setToolTip(str(directory))
        self.content.setEnabled(not active)
        self.filename.setEnabled(not active)
        self.change_output.setEnabled(not active)
        self.start.setEnabled(not active)
        self.cancel.setVisible(active)
        self.progress.setVisible(active)
        self.open_file.setVisible(not active and self.result is not None)
        self.open_folder.setVisible(not active and self.result is not None)

    def open_result(self, folder: bool) -> None:
        if self.result is None:
            return
        path = self.result.path.parent if folder else self.result.path
        if not path.exists() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.summary.setText(self.tr("无法打开。文件可能已被移动，或系统没有可用的打开方式。"))
