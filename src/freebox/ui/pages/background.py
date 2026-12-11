from pathlib import Path

from PIL import Image
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from freebox.core.task_manager import OperationTask, TaskResult
from freebox.tools.image.background import BACKGROUND_TOOL, Cutout, remove_background, save_cutout
from freebox.tools.image.processing import IMAGE_SUFFIXES
from freebox.ui.preferences import preferred_output
from freebox.ui.theme import theme_color
from freebox.ui.widgets import DropArea, button, label, tool_badge


class ImagePreview(QWidget):
    def __init__(self, placeholder: str) -> None:
        super().__init__()
        self.setMinimumSize(125, 118)
        self.setAccessibleName(placeholder)
        self.placeholder = placeholder
        self.pixmap = QPixmap()
        tile = QPixmap(24, 24)
        tile.fill(QColor("#ffffff"))
        with QPainter(tile) as painter:
            painter.fillRect(0, 0, 12, 12, QColor("#dcdee2"))
            painter.fillRect(12, 12, 12, 12, QColor("#dcdee2"))
        self.checkerboard = QBrush(tile)

    def set_image(self, image: Image.Image | None) -> None:
        if image is None:
            self.pixmap = QPixmap()
        else:
            native = QImage(
                image.tobytes(),
                image.width,
                image.height,
                image.width * 4,
                QImage.Format.Format_RGBA8888,
            )
            self.pixmap = QPixmap.fromImage(native)
        self.update()

    def paintEvent(self, event) -> None:
        with QPainter(self) as painter:
            painter.fillRect(self.rect(), theme_color("rail"))
            if self.pixmap.isNull():
                painter.setPen(theme_color("muted"))
                painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.placeholder)
                return
            size = self.pixmap.size().scaled(
                QSize(self.width() - 12, self.height() - 12), Qt.AspectRatioMode.KeepAspectRatio
            )
            width, height = size.width(), size.height()
            bounds = QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)
            painter.fillRect(bounds, self.checkerboard)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawPixmap(bounds, self.pixmap, QRectF(self.pixmap.rect()))


class BackgroundPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.source: Path | None = None
        self.cutout: Cutout | None = None
        self.task: OperationTask[Cutout] | OperationTask[Path] | None = None
        self.closing = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 24, 34, 28)
        layout.setSpacing(14)
        heading = QHBoxLayout()
        heading.setSpacing(14)
        heading.addWidget(tool_badge(BACKGROUND_TOOL, 56))
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label(self.tr(BACKGROUND_TOOL.title), "PageTitle"))
        titles.addWidget(label(self.tr(BACKGROUND_TOOL.description), "Muted"))
        heading.addLayout(titles, 1)
        layout.addLayout(heading)

        self.drop = DropArea()
        self.drop.files_dropped.connect(self.set_source)
        drop_row = QHBoxLayout(self.drop)
        drop_row.setContentsMargins(12, 9, 12, 9)
        self.source_name = QLineEdit()
        self.source_name.setReadOnly(True)
        self.source_name.setAccessibleName(self.tr("原图路径"))
        self.source_name.setPlaceholderText(self.tr("选择或拖入一张图片"))
        drop_row.addWidget(self.source_name, 1)
        self.choose = button(self.tr("选择图片"))
        self.choose.clicked.connect(self.pick_image)
        drop_row.addWidget(self.choose)
        layout.addWidget(self.drop)

        views = QHBoxLayout()
        views.setSpacing(14)
        self.original = ImagePreview(self.tr("原图将在处理后显示"))
        self.preview = ImagePreview(self.tr("处理后在这里预览"))
        for canvas, title in (
            (self.original, self.tr("原图")),
            (self.preview, self.tr("透明 PNG 预览")),
        ):
            column = QVBoxLayout()
            column.addWidget(label(title, "SectionTitle"))
            column.addWidget(canvas, 1)
            views.addLayout(column, 1)
        layout.addLayout(views, 1)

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
        self.start = button(self.tr("开始去背景"), "Primary")
        self.start.clicked.connect(self.start_cutout)
        footer.addWidget(self.start)
        self.save = button(self.tr("保存透明 PNG"))
        self.save.clicked.connect(self.choose_output)
        footer.addWidget(self.save)
        layout.addLayout(footer)
        self.refresh_controls()

    def pick_image(self) -> None:
        filters = " ".join(f"*{suffix}" for suffix in IMAGE_SUFFIXES)
        folder = self.source.parent if self.source else Path.home()
        chosen, _ = QFileDialog.getOpenFileName(
            self, self.tr("选择要去背景的图片"), str(folder), self.tr("图片 ({})").format(filters)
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
        self.clear_preview()
        self.summary.clear()
        self.refresh_controls()

    def clear_preview(self) -> None:
        self.cutout = None
        self.original.set_image(None)
        self.preview.set_image(None)

    def start_cutout(self) -> None:
        source = self.source
        if source is None or self.task is not None:
            return
        self.clear_preview()
        self.start_task(
            OperationTask(lambda cancellation, _: remove_background(source, cancellation), self),
            self.tr("正在去背景…"),
        )

    def choose_output(self) -> None:
        cutout = self.cutout
        if cutout is None or self.task is not None:
            return
        directory = preferred_output(self, cutout.source.parent)
        default = directory / f"{cutout.source.stem} - 去背景.png"
        chosen, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("保存透明 PNG"),
            str(default),
            self.tr("PNG 图片 (*.png)"),
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not chosen:
            return
        target = Path(chosen)
        if target.suffix.lower() != ".png":
            target = target.with_name(target.name + ".png")
        self.start_task(
            OperationTask(lambda cancellation, _: save_cutout(cutout, target, cancellation), self),
            self.tr("正在保存…"),
        )

    def start_task(self, task: OperationTask, status: str) -> None:
        self.task = task
        self.summary.setText(status)
        self.cancel.setEnabled(True)
        task.result_ready.connect(self.show_result)
        task.finished.connect(self.finish_task)
        self.refresh_controls()
        task.start()

    def cancel_conversion(self) -> None:
        if self.task is not None:
            self.task.cancel()
            self.cancel.setEnabled(False)
            self.summary.setText(self.tr("正在取消…"))

    def show_result(self, result: TaskResult[Cutout | Path]) -> None:
        if isinstance(result.output, Path):
            self.summary.setText(self.tr("已保存 · {}").format(result.output))
        elif result.cancelled or self.task.cancellation.is_set():
            self.summary.setText(self.tr("已取消当前操作。"))
        elif result.error:
            self.summary.setText(result.error)
        elif result.output is not None:
            self.cutout = result.output
            self.original.set_image(self.cutout.original_preview)
            self.preview.set_image(self.cutout.preview)
            self.summary.setText(self.tr("预览完成 · {} × {} 像素").format(*self.cutout.image.size))

    def finish_task(self) -> None:
        task, self.task = self.task, None
        task.deleteLater()
        self.refresh_controls()
        if self.closing:
            self.window().close()

    def refresh_controls(self) -> None:
        active = self.task is not None
        self.drop.setEnabled(not active)
        self.start.setEnabled(not active and self.source is not None)
        self.save.setEnabled(not active and self.cutout is not None)
        self.cancel.setVisible(active)
        self.progress.setVisible(active)
