from functools import partial
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QImage,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QProgressBar,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from freebox.core.errors import TaskError
from freebox.core.task_manager import BatchTask, OperationTask, TaskResult
from freebox.tools.image.id_photo import (
    BLUE,
    ID_PHOTO_TOOL,
    ONE_INCH,
    RED,
    TWO_INCH,
    WHITE,
    Box,
    PhotoCrop,
    PhotoResult,
    PhotoSource,
    export_photo,
    load_photo,
    render_photo,
)
from freebox.tools.image.processing import ImageFormat
from freebox.ui.preferences import preferred_output
from freebox.ui.theme import theme_color
from freebox.ui.widgets import DropArea, button, label, tool_badge


class PhotoCanvas(QWidget):
    frame_moved = Signal(object, object)

    def __init__(self, placeholder: str) -> None:
        super().__init__()
        self.setMinimumSize(125, 118)
        self.setAccessibleName(placeholder)
        self.placeholder = placeholder
        self.pixmap = QPixmap()
        self.crop: Box | None = None
        self.drag = None

    def set_image(self, image: Image.Image | None) -> None:
        if image is None:
            self.pixmap = QPixmap()
        else:
            data = image.convert("RGBA").tobytes()
            native = QImage(
                data, image.width, image.height, image.width * 4, QImage.Format.Format_RGBA8888
            )
            self.pixmap = QPixmap.fromImage(native)
        self.update()

    def set_crop(self, crop: Box | None) -> None:
        self.crop = crop
        if self.drag is None:
            self.setCursor(Qt.CursorShape.OpenHandCursor if crop else Qt.CursorShape.ArrowCursor)
        self.update()

    def image_rect(self) -> QRectF:
        if self.pixmap.isNull():
            return QRectF()
        scale = min(
            (self.width() - 12) / self.pixmap.width(), (self.height() - 12) / self.pixmap.height()
        )
        w, h = self.pixmap.width() * scale, self.pixmap.height() * scale
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def crop_rect(self, image: QRectF) -> QRectF:
        x0, y0, x1, y1 = self.crop
        return QRectF(
            image.x() + x0 * image.width(),
            image.y() + y0 * image.height(),
            (x1 - x0) * image.width(),
            (y1 - y0) * image.height(),
        )

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), theme_color("rail"))
        bounds = self.image_rect()
        if bounds.isEmpty():
            painter.setPen(theme_color("muted"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.placeholder)
            return
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.fillRect(bounds, Qt.GlobalColor.white)
        painter.drawPixmap(bounds, self.pixmap, QRectF(self.pixmap.rect()))
        if self.crop is not None:
            crop = self.crop_rect(bounds)
            shade = QPainterPath()
            shade.addRect(bounds)
            shade.addRect(crop)
            painter.fillPath(shade, QColor(10, 30, 33, 125))
            painter.setPen(QPen(Qt.GlobalColor.white, 2))
            painter.drawRect(crop)

    def mousePressEvent(self, event) -> None:
        image = self.image_rect()
        if self.crop is not None and event.button() == Qt.MouseButton.LeftButton:
            crop = self.crop_rect(image)
            if crop.contains(event.position()):
                self.drag = (event.position(), image, crop)
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self.drag is None:
            return
        pointer, image, crop = self.drag
        delta = event.position() - pointer
        free_x, free_y = image.width() - crop.width(), image.height() - crop.height()
        x = (crop.x() - image.x() + delta.x()) / free_x if free_x > 0.01 else None
        y = (crop.y() - image.y() + delta.y()) / free_y if free_y > 0.01 else None
        self.frame_moved.emit(x, y)

    def mouseReleaseEvent(self, event) -> None:
        if self.drag is not None and event.button() == Qt.MouseButton.LeftButton:
            self.drag = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        super().mouseReleaseEvent(event)


class IdPhotoPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.path: Path | None = None
        self.source: PhotoSource | None = None
        self.destination: Path | None = None
        self.result: PhotoResult | None = None
        self.task: BatchTask[PhotoSource] | OperationTask[PhotoResult] | None = None
        self.closing = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 18, 34, 17)
        layout.setSpacing(9)

        heading = QHBoxLayout()
        heading.addWidget(tool_badge(ID_PHOTO_TOOL, 46))
        heading.addWidget(label(self.tr(ID_PHOTO_TOOL.title), "PageTitle"), 1)
        layout.addLayout(heading)

        self.drop = DropArea()
        self.drop.files_dropped.connect(self.add_files)
        drop_row = QHBoxLayout(self.drop)
        drop_row.setContentsMargins(12, 5, 12, 5)
        self.source_name = label(self.tr("拖入一张人像照片"), "SectionTitle")
        self.source_name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        drop_row.addWidget(self.source_name, 1)
        self.choose = button(self.tr("选择照片"))
        self.choose.clicked.connect(self.choose_photo)
        drop_row.addWidget(self.choose)
        layout.addWidget(self.drop)

        self.settings = QFrame(objectName="Panel")
        settings = QGridLayout(self.settings)
        settings.setContentsMargins(12, 7, 12, 7)
        self.preset = QComboBox()
        self.preset.setAccessibleName(self.tr("证件照尺寸"))
        self.preset.addItem(self.tr("一寸（295 × 413）"), ONE_INCH)
        self.preset.addItem(self.tr("二寸（413 × 579）"), TWO_INCH)
        self.preset.addItem(self.tr("自定义像素"))
        settings.addWidget(self._buddy(self.tr("尺寸"), self.preset), 0, 0)
        settings.addWidget(self.preset, 0, 1)
        self.custom = QWidget()
        custom = QHBoxLayout(self.custom)
        custom.setContentsMargins(0, 0, 0, 0)
        custom.setSpacing(3)
        self.photo_width = self._dimension(self.tr("宽度"), ONE_INCH[0])
        self.photo_height = self._dimension(self.tr("高度"), ONE_INCH[1])
        custom.addWidget(self._buddy(self.tr("宽"), self.photo_width))
        custom.addWidget(self.photo_width)
        custom.addWidget(self._buddy(self.tr("高"), self.photo_height))
        custom.addWidget(self.photo_height)
        custom.addStretch()
        settings.addWidget(self.custom, 0, 2, 1, 3)

        self.background = QComboBox()
        self.background.setAccessibleName(self.tr("证件照背景"))
        for title, color in (
            (self.tr("保留原背景"), None),
            (self.tr("白色背景"), WHITE),
            (self.tr("蓝色背景"), BLUE),
            (self.tr("红色背景"), RED),
        ):
            self.background.addItem(title, color)
        settings.addWidget(self._buddy(self.tr("背景"), self.background), 1, 0)
        settings.addWidget(self.background, 1, 1)
        self.limit = QCheckBox(self.tr("限制文件大小"))
        settings.addWidget(self.limit, 1, 2)
        self.target = QSpinBox()
        self.target.setAccessibleName(self.tr("目标大小"))
        self.target.setRange(1, 99_999)
        self.target.setValue(100)
        self.target.setSuffix(" KB")
        settings.addWidget(self.target, 1, 3)
        settings.setColumnStretch(4, 1)
        self.background_hint = label("", "Muted")
        self.background_hint.setWordWrap(True)
        settings.addWidget(self.background_hint, 2, 0, 1, 5)
        layout.addWidget(self.settings)

        views = QHBoxLayout()
        self.original = PhotoCanvas(self.tr("原图与裁剪框"))
        self.original.frame_moved.connect(self.move_frame)
        self.preview = PhotoCanvas(self.tr("导出预览"))
        for canvas, title in (
            (self.original, self.tr("原图 · 拖动白色裁剪框")),
            (self.preview, self.tr("导出预览")),
        ):
            column = QVBoxLayout()
            column.setSpacing(4)
            column.addWidget(label(title, "SectionTitle"))
            column.addWidget(canvas, 1)
            views.addLayout(column, 1)
        layout.addLayout(views, 1)

        self.adjustments = QWidget()
        adjustments = QHBoxLayout(self.adjustments)
        adjustments.setContentsMargins(0, 0, 0, 0)
        self.zoom = self._slider(self.tr("裁剪缩放"), 100, 500, 100)
        self.horizontal = self._slider(self.tr("横向位置"), 0, 1000, 500)
        self.vertical = self._slider(self.tr("纵向位置"), 0, 1000, 500)
        for control, name in (
            (self.zoom, self.tr("缩放")),
            (self.horizontal, self.tr("左右")),
            (self.vertical, self.tr("上下")),
        ):
            adjustments.addWidget(self._buddy(name, control))
            adjustments.addWidget(control, 1)
        layout.addWidget(self.adjustments)

        destination = QHBoxLayout()
        destination.addWidget(label(self.tr("保存到"), "SectionTitle"))
        self.location = QLineEdit()
        self.location.setAccessibleName(self.tr("保存位置"))
        self.location.setReadOnly(True)
        self.location.setPlaceholderText(self.tr("原照片所在的文件夹"))
        destination.addWidget(self.location, 1)
        self.change_output = button(self.tr("选择位置"))
        self.change_output.clicked.connect(self.choose_output)
        destination.addWidget(self.change_output)
        layout.addLayout(destination)

        self.progress = QProgressBar()
        self.progress.setFixedHeight(4)
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 0)
        layout.addWidget(self.progress)
        footer = QHBoxLayout()
        self.summary = label(self.tr("请选择一张照片。"), "SectionTitle")
        self.summary.setWordWrap(True)
        footer.addWidget(self.summary, 1)
        self.open_file = button(self.tr("打开证件照"), "Quiet")
        self.open_file.clicked.connect(self.open_result)
        footer.addWidget(self.open_file)
        self.cancel = button(self.tr("取消"))
        self.cancel.clicked.connect(self.cancel_conversion)
        footer.addWidget(self.cancel)
        self.start = button(self.tr("导出证件照"), "Primary")
        self.start.clicked.connect(self.start_processing)
        footer.addWidget(self.start)
        layout.addLayout(footer)

        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.setInterval(70)
        self.preview_timer.timeout.connect(self.update_preview)
        self.preset.currentIndexChanged.connect(self.settings_changed)
        self.background.currentIndexChanged.connect(self.settings_changed)
        for control in (
            self.photo_width,
            self.photo_height,
            self.zoom,
            self.horizontal,
            self.vertical,
        ):
            control.valueChanged.connect(self.settings_changed)
        self.target.valueChanged.connect(self.output_changed)
        self.limit.toggled.connect(self.output_changed)
        shortcut = QShortcut(QKeySequence.StandardKey.Open, self)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self.choose_photo)
        self.settings_changed()

    @staticmethod
    def _buddy(text: str, widget: QWidget):
        caption = label(text, "Muted")
        caption.setBuddy(widget)
        return caption

    @staticmethod
    def _dimension(name: str, value: int) -> QSpinBox:
        field = QSpinBox()
        field.setAccessibleName(name)
        field.setRange(1, ImageFormat.JPEG.max_dimension)
        field.setValue(value)
        return field

    @staticmethod
    def _slider(name: str, minimum: int, maximum: int, value: int) -> QSlider:
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setAccessibleName(name)
        slider.setRange(minimum, maximum)
        slider.setValue(value)
        slider.setSingleStep(10)
        slider.setPageStep(50)
        return slider

    def choose_photo(self) -> None:
        if self.task is None:
            initial = str(self.path.parent) if self.path else ""
            formats = " ".join(f"*{suffix}" for suffix in ID_PHOTO_TOOL.formats)
            filename, _ = QFileDialog.getOpenFileName(
                self, self.tr("选择一张照片"), initial, self.tr("图片 ({})").format(formats)
            )
            if filename:
                self.add_files([filename])

    def add_files(self, paths: list[str]) -> None:
        if self.task is not None or not paths:
            return
        if len(paths) != 1:
            self.summary.setText(self.tr("请一次选择一张照片。"))
            return
        self.preview_timer.stop()
        self.path = Path(paths[0]).absolute()
        self.source = self.result = None
        self.original.set_crop(None)
        self.original.set_image(None)
        self.preview.set_image(None)
        self.source_name.setText(self.path.name)
        self.source_name.setToolTip(str(self.path))
        self.summary.setText(self.tr("正在读取照片…"))
        self.task = BatchTask((self.path,), load_photo, self)
        self.task.file_finished.connect(self.show_source)
        self.start_task()

    def show_source(self, path: Path, result: TaskResult[PhotoSource]) -> None:
        self.source = result.output
        if self.source is None:
            self.summary.setText(result.error or self.tr("已取消读取照片。"))
            return
        self.original.set_image(self.source.preview)
        self.zoom.setValue(100)
        self.horizontal.setValue(500)
        self.vertical.setValue(500)
        self.settings_changed()

    def crop(self) -> PhotoCrop:
        size = self.preset.currentData() or (self.photo_width.value(), self.photo_height.value())
        return PhotoCrop(
            tuple(size),
            zoom=self.zoom.value(),
            horizontal=self.horizontal.value(),
            vertical=self.vertical.value(),
            background=self.background.currentData(),
        )

    def move_frame(self, x: float | None, y: float | None) -> None:
        if x is not None:
            self.horizontal.setValue(round(x * 1000))
        if y is not None:
            self.vertical.setValue(round(y * 1000))

    def settings_changed(self) -> None:
        self.custom.setVisible(self.preset.currentData() is None)
        self.background_hint.setText(
            self.tr("JPG 导出会把透明区域填为白色。")
            if self.background.currentData() is None
            else self.tr("适用于透明或纯色背景。请在预览中检查人物边缘。")
        )
        if self.source is not None:
            self.original.set_crop(self.crop().region(self.source.image.size))
            self.preview_timer.start()
        self.output_changed()

    def update_preview(self) -> None:
        if self.source is None:
            return
        try:
            self.preview.set_image(render_photo(self.source, self.crop(), preview_edge=260))
        except TaskError as error:
            self.preview.set_image(None)
            if self.task is None and self.result is None:
                self.summary.setText(str(error))

    def output_changed(self) -> None:
        self.result = None
        if self.source is not None and self.task is None:
            w, h = self.crop().size
            self.summary.setText(self.tr("导出 JPG · {} × {} 像素").format(w, h))
        self.refresh_controls()

    def choose_output(self) -> None:
        initial = self.destination or preferred_output(
            self, self.path.parent if self.path else Path.home()
        )
        path = QFileDialog.getExistingDirectory(self, self.tr("选择保存文件夹"), str(initial))
        if path:
            self.destination = Path(path)
            self.output_changed()

    def start_processing(self) -> None:
        if self.task is not None or self.source is None:
            return
        destination = self.destination or preferred_output(self, self.source.path.parent)
        target = self.target.value() * 1024 if self.limit.isChecked() else None
        self.result = None
        self.summary.setText(self.tr("正在导出证件照…"))
        operation = partial(export_photo, self.source, self.crop(), destination, target)
        self.task = OperationTask(lambda cancel, progress: operation(cancel), self)
        self.task.result_ready.connect(self.show_result)
        self.start_task()

    def show_result(self, result: TaskResult[PhotoResult]) -> None:
        self.result = result.output
        if self.result is None:
            self.summary.setText(result.error or self.tr("已取消，未生成证件照。"))
        else:
            w, h = self.result.size
            self.summary.setText(
                self.tr("已保存 · {} × {} 像素 · {:,} 字节").format(w, h, self.result.output_bytes)
            )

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
        if isinstance(task, BatchTask) and self.source is not None:
            self.output_changed()
        else:
            self.refresh_controls()
        if self.closing:
            self.window().close()

    def refresh_controls(self) -> None:
        active = self.task is not None
        folder = self.destination or preferred_output(self, self.path.parent if self.path else None)
        self.location.setText(str(folder) if folder else "")
        self.location.setCursorPosition(0)
        self.location.setToolTip(self.location.text())
        self.drop.setEnabled(not active)
        self.settings.setEnabled(not active)
        self.adjustments.setEnabled(not active and self.source is not None)
        self.original.setEnabled(not active)
        self.target.setEnabled(self.limit.isChecked())
        self.change_output.setEnabled(not active)
        self.start.setEnabled(not active and self.source is not None)
        self.cancel.setVisible(active)
        self.progress.setVisible(active)
        self.open_file.setVisible(not active and self.result is not None)

    def open_result(self) -> None:
        if self.result is not None:
            path = self.result.path
            if not path.exists() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                self.summary.setText(self.tr("无法打开，请检查文件是否已移动。"))
