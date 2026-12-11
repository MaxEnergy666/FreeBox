from functools import partial
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QProgressBar,
    QSpinBox,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from freebox.core.errors import TaskError
from freebox.core.task_manager import BatchTask, TaskResult
from freebox.core.tool_registry import ToolInfo
from freebox.tools.image.compression import CompressionOptions, CompressionResult, compress_image
from freebox.tools.image.processing import (
    DEFAULT_QUALITY,
    MAX_PIXELS,
    ConvertOptions,
    ImageFormat,
    ImageResult,
    ResizeMode,
    ResizeOptions,
    process_image,
)
from freebox.ui.pages.compression import KILOBYTE, MEGABYTE, CompressionSettings
from freebox.ui.preferences import preferred_output
from freebox.ui.widgets import DropArea, button, icon_badge, label, set_status_color, tool_badge

PATH_ROLE = Qt.ItemDataRole.UserRole


def _file_size_text(bytes_count: int) -> str:
    if bytes_count >= MEGABYTE:
        return f"{bytes_count / MEGABYTE:.2f} MB"
    if bytes_count >= KILOBYTE:
        return f"{bytes_count / KILOBYTE:.2f} KB"
    return f"{bytes_count} B"


class ConvertSettings(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.color = QColor("#ffffff")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        row = QHBoxLayout()
        format_label = label(self.tr("输出格式"), "SectionTitle")
        row.addWidget(format_label)
        self.format = QComboBox()
        self.format.setAccessibleName(self.tr("输出格式"))
        self.format.setMinimumHeight(34)
        format_label.setBuddy(self.format)
        for kind, title in (
            (ImageFormat.PNG, "PNG"),
            (ImageFormat.JPEG, "JPG / JPEG"),
            (ImageFormat.WEBP, "WebP"),
            (ImageFormat.BMP, "BMP"),
        ):
            self.format.addItem(title, kind)
        row.addWidget(self.format)
        self.format_hint = label("", "Muted")
        self.format_hint.setWordWrap(True)
        row.addWidget(self.format_hint, 1)
        layout.addLayout(row)

        self.extra = QWidget()
        extra = QHBoxLayout(self.extra)
        extra.setContentsMargins(0, 0, 0, 0)
        extra.setSpacing(8)
        self.quality_label = label(self.tr("输出质量"), "SectionTitle")
        extra.addWidget(self.quality_label)
        self.quality = QSpinBox()
        self.quality.setAccessibleName(self.tr("输出质量"))
        self.quality.setRange(1, 100)
        self.quality.setSuffix("%")
        self.quality.setValue(DEFAULT_QUALITY)
        self.quality.setMinimumHeight(32)
        self.quality.setMinimumWidth(80)
        self.quality_label.setBuddy(self.quality)
        extra.addWidget(self.quality)
        self.background_label = label(self.tr("透明区域底色"), "SectionTitle")
        extra.addWidget(self.background_label)
        self.background = button("")
        self.background.setAccessibleName(self.tr("选择透明区域底色"))
        self.background.clicked.connect(self.choose_color)
        extra.addWidget(self.background)
        extra.addStretch(1)
        layout.addWidget(self.extra)
        self.format.currentIndexChanged.connect(self.refresh)
        self.update_color()
        self.refresh()

    def choose_color(self) -> None:
        color = QColorDialog.getColor(self.color, self, self.tr("选择透明区域的底色"))
        if color.isValid():
            self.color = color
            self.update_color()

    def update_color(self) -> None:
        swatch = QPixmap(16, 16)
        swatch.fill(self.color)
        self.background.setIcon(QIcon(swatch))
        self.background.setText(self.color.name().upper())

    def refresh(self) -> None:
        kind = self.format.currentData()
        self.quality_label.setVisible(kind.supports_quality)
        self.quality.setVisible(kind.supports_quality)
        self.background_label.setVisible(not kind.supports_alpha)
        self.background.setVisible(not kind.supports_alpha)
        self.extra.setVisible(kind.supports_quality or not kind.supports_alpha)
        self.format_hint.setText(
            self.tr("保留像素尺寸和透明区域。")
            if kind.supports_alpha
            else self.tr("保留像素尺寸，透明区域填充底色。")
        )

    def options(self) -> ConvertOptions:
        color = (self.color.red(), self.color.green(), self.color.blue())
        return ConvertOptions(self.format.currentData(), self.quality.value(), color)


class ResizeSettings(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        method = QHBoxLayout()
        method_label = label(self.tr("调整方式"), "SectionTitle")
        method.addWidget(method_label)
        self.mode = QComboBox()
        self.mode.setAccessibleName(self.tr("调整方式"))
        self.mode.setMinimumHeight(34)
        method_label.setBuddy(self.mode)
        for mode, title in (
            (ResizeMode.DIMENSIONS, self.tr("指定宽高")),
            (ResizeMode.PERCENT, self.tr("按百分比缩放")),
            (ResizeMode.MAXIMUM, self.tr("限制最大尺寸")),
        ):
            self.mode.addItem(title, mode)
        method.addWidget(self.mode)
        self.hint = label("", "Muted")
        self.hint.setWordWrap(True)
        method.addWidget(self.hint, 1)
        layout.addLayout(method)

        self.size_row = QWidget()
        dimensions = QHBoxLayout(self.size_row)
        dimensions.setContentsMargins(0, 0, 0, 0)
        dimensions.setSpacing(8)
        self.width_label = label(self.tr("宽度"), "SectionTitle")
        self.height_label = label(self.tr("高度"), "SectionTitle")
        self.width = QSpinBox()
        self.height = QSpinBox()
        for title, field in ((self.width_label, self.width), (self.height_label, self.height)):
            field.setRange(0, MAX_PIXELS or 100_000_000)
            field.setSpecialValueText(self.tr("未指定"))
            field.setSuffix(self.tr(" 像素"))
            field.setMinimumHeight(32)
            field.setMinimumWidth(94)
            title.setBuddy(field)
            dimensions.addWidget(title)
            dimensions.addWidget(field)
        self.lock_ratio = QCheckBox(self.tr("保持宽高比"))
        self.lock_ratio.setChecked(True)
        self.lock_ratio.toggled.connect(self.refresh)
        dimensions.addWidget(self.lock_ratio)
        dimensions.addStretch(1)
        layout.addWidget(self.size_row)

        self.percent_row = QWidget()
        percentage = QHBoxLayout(self.percent_row)
        percentage.setContentsMargins(0, 0, 0, 0)
        percent_label = label(self.tr("缩放比例"), "SectionTitle")
        percentage.addWidget(percent_label)
        self.percent = QDoubleSpinBox()
        self.percent.setAccessibleName(self.tr("缩放比例"))
        self.percent.setDecimals(2)
        self.percent.setRange(0.01, (MAX_PIXELS or 100_000_000) * 100)
        self.percent.setSuffix("%")
        self.percent.setValue(100)
        self.percent.setMinimumHeight(32)
        self.percent.setMinimumWidth(100)
        percent_label.setBuddy(self.percent)
        percentage.addWidget(self.percent)
        percentage.addStretch(1)
        layout.addWidget(self.percent_row)

        self.mode.currentIndexChanged.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        mode = self.mode.currentData()
        self.size_row.setVisible(mode != ResizeMode.PERCENT)
        self.percent_row.setVisible(mode == ResizeMode.PERCENT)
        self.lock_ratio.setVisible(mode == ResizeMode.DIMENSIONS)
        max_size = mode == ResizeMode.MAXIMUM
        self.width_label.setText(self.tr("最大宽度") if max_size else self.tr("宽度"))
        self.height_label.setText(self.tr("最大高度") if max_size else self.tr("高度"))
        self.width.setAccessibleName(self.width_label.text())
        self.height.setAccessibleName(self.height_label.text())
        if mode == ResizeMode.PERCENT:
            hint = self.tr("按同一比例缩放每张图片。")
        elif max_size:
            hint = self.tr("可只填一边，小于限制的图片保持原尺寸。")
        elif self.lock_ratio.isChecked():
            hint = self.tr("可只填一边，填写两边时等比放入指定尺寸。")
        else:
            hint = self.tr("填写宽度和高度，图片将调整为指定尺寸。")
        self.hint.setText(hint)

    def options(self) -> ResizeOptions:
        return ResizeOptions(
            self.mode.currentData(),
            width=self.width.value(),
            height=self.height.value(),
            percent=self.percent.value(),
            lock_ratio=self.lock_ratio.isChecked(),
        )


class ImagePage(QWidget):
    def __init__(
        self, tool: ToolInfo, settings: ConvertSettings | ResizeSettings | CompressionSettings
    ) -> None:
        super().__init__()
        self.settings = settings
        self.destination: Path | None = None
        self.items: dict[Path, QTreeWidgetItem] = {}
        self.results: dict[Path, TaskResult[ImageResult | CompressionResult]] = {}
        self.task: BatchTask[ImageResult | CompressionResult] | None = None
        self.closing = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 20, 34, 18)
        layout.setSpacing(9)
        heading = QHBoxLayout()
        heading.setSpacing(14)
        heading.addWidget(tool_badge(tool, 52))
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label(self.tr(tool.title), "PageTitle"))
        titles.addWidget(label(self.tr(tool.description), "Muted"))
        heading.addLayout(titles, 1)
        layout.addLayout(heading)

        self.drop = DropArea()
        drop = QHBoxLayout(self.drop)
        drop.setContentsMargins(20, 10, 20, 10)
        drop.setSpacing(14)
        drop.addWidget(icon_badge("upload", 42))
        drop_titles = QVBoxLayout()
        drop_titles.setSpacing(3)
        drop_titles.addWidget(label(self.tr("拖入图片"), "SectionTitle"))
        drop_titles.addWidget(label(self.tr("可一次添加多张图片"), "Muted"))
        drop.addLayout(drop_titles, 1)
        self.choose = button(self.tr("选择文件"))
        self.choose.clicked.connect(self.choose_files)
        self.drop.files_dropped.connect(self.add_files)
        drop.addWidget(self.choose)
        layout.addWidget(self.drop)

        options = QFrame(objectName="Panel")
        options_layout = QVBoxLayout(options)
        options_layout.setContentsMargins(14, 9, 14, 9)
        options_layout.setSpacing(8)
        options_layout.addWidget(settings)
        target = QHBoxLayout()
        target.addWidget(label(self.tr("保存位置"), "SectionTitle"))
        self.folder_text = QLineEdit(self.tr("原图片所在文件夹"))
        self.folder_text.setReadOnly(True)
        self.folder_text.setAccessibleName(self.tr("保存位置"))
        target.addWidget(self.folder_text, 1)
        self.choose_folder = button(self.tr("更改"))
        self.choose_folder.clicked.connect(self.choose_output)
        target.addWidget(self.choose_folder)
        self.reset_folder = button(self.tr("恢复默认"), "Quiet")
        self.reset_folder.clicked.connect(partial(self.set_output, None))
        target.addWidget(self.reset_folder)
        options_layout.addLayout(target)
        layout.addWidget(options)

        list_actions = QHBoxLayout()
        self.file_count = label("", "SectionTitle")
        list_actions.addWidget(self.file_count, 1)
        self.remove = button(self.tr("移除所选"), "Quiet")
        self.remove.clicked.connect(self.remove_selected)
        list_actions.addWidget(self.remove)
        self.clear = button(self.tr("清空"), "Quiet")
        self.clear.clicked.connect(self.clear_files)
        list_actions.addWidget(self.clear)
        layout.addLayout(list_actions)

        self.files = QTreeWidget(objectName="FileList")
        self.files.setAccessibleName(self.tr("待处理图片"))
        self.files.setRootIsDecorated(False)
        self.files.setUniformRowHeights(True)
        self.files.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        if isinstance(settings, CompressionSettings):
            columns = (self.tr("原大小"), self.tr("输出大小"))
        else:
            columns = (self.tr("原尺寸"), self.tr("输出尺寸"))
        self.files.setHeaderLabels([self.tr("文件名"), *columns, self.tr("状态")])
        self.files.header().setStretchLastSection(False)
        self.files.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column, width in ((1, 104), (2, 104), (3, 104)):
            self.files.header().setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
            self.files.setColumnWidth(column, width)
        self.files.setMinimumHeight(92)
        self.files.itemSelectionChanged.connect(self.refresh_selection)
        layout.addWidget(self.files, 1)

        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(5)
        layout.addWidget(self.progress)
        footer = QHBoxLayout()
        self.summary = label("", "SectionTitle")
        self.summary.setWordWrap(True)
        footer.addWidget(self.summary, 1)
        self.cancel = button(self.tr("取消"))
        self.cancel.clicked.connect(self.cancel_conversion)
        footer.addWidget(self.cancel)
        if isinstance(settings, CompressionSettings):
            action = self.tr("开始压缩")
        elif isinstance(settings, ConvertSettings):
            action = self.tr("开始转换")
        else:
            action = self.tr("开始调整")
        self.start = button(action, "Primary")
        self.start.clicked.connect(self.start_processing)
        footer.addWidget(self.start)
        layout.addLayout(footer)

        result_row = QHBoxLayout()
        self.detail = label("", "Muted")
        self.detail.setWordWrap(True)
        result_row.addWidget(self.detail, 1)
        self.open_file = button(self.tr("打开图片"), "Quiet")
        self.open_file.clicked.connect(partial(self.open_result, False))
        result_row.addWidget(self.open_file)
        self.open_folder = button(self.tr("打开文件夹"), "Quiet")
        self.open_folder.clicked.connect(partial(self.open_result, True))
        result_row.addWidget(self.open_folder)
        layout.addLayout(result_row)

        shortcut = QShortcut(QKeySequence.StandardKey.Open, self)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self.choose_files)
        self.show_summary()
        self.refresh_controls()

    def choose_files(self) -> None:
        if self.task is None:
            paths, _ = QFileDialog.getOpenFileNames(
                self,
                self.tr("选择图片"),
                "",
                self.tr("图片 (*.jpg *.jpeg *.png *.webp *.bmp);;所有文件 (*)"),
            )
            self.add_files(paths)

    def add_files(self, filenames: list[str]) -> None:
        if self.task is not None or not filenames:
            return
        for filename in filenames:
            path = Path(filename).absolute()
            if path in self.items:
                continue
            row = QTreeWidgetItem([path.name, "", "", self.tr("等待处理")])
            row.setData(0, PATH_ROLE, str(path))
            row.setToolTip(0, str(path))
            row.setSizeHint(0, QSize(0, 32))
            self.items[path] = row
            self.files.addTopLevelItem(row)
        self.show_summary()
        self.refresh_controls()

    def remove_selected(self) -> None:
        for row in self.files.selectedItems():
            path = Path(row.data(0, PATH_ROLE))
            self.items.pop(path)
            self.results.pop(path, None)
            self.files.takeTopLevelItem(self.files.indexOfTopLevelItem(row))
        self.show_summary()
        self.refresh_controls()

    def clear_files(self) -> None:
        self.items.clear()
        self.results.clear()
        self.files.clear()
        self.show_summary()
        self.refresh_controls()

    def choose_output(self) -> None:
        first = next(iter(self.items), None)
        directory = self.destination or preferred_output(
            self, first.parent if first else Path.home()
        )
        chosen = QFileDialog.getExistingDirectory(self, self.tr("选择保存文件夹"), str(directory))
        if chosen:
            self.set_output(Path(chosen))

    def set_output(self, destination: Path | None) -> None:
        self.destination = destination
        self.refresh_controls()

    def start_processing(self) -> None:
        if self.task is not None or not self.items:
            return
        options = self.settings.options()
        try:
            options.validate()
        except TaskError as error:
            self.summary.setText(str(error))
            return
        self.results.clear()
        for row in self.items.values():
            for column in (1, 2):
                row.setText(column, "")
                row.setToolTip(column, "")
            self.set_status(row, self.tr("等待处理"), "muted")
        destination = self.destination or preferred_output(self)
        if isinstance(options, CompressionOptions):
            process = partial(compress_image, options=options, output_dir=destination)
        else:
            process = partial(process_image, options=options, output_dir=destination)
        self.task = BatchTask(tuple(self.items), process, self)
        self.task.file_started.connect(self.show_current_file)
        self.task.file_finished.connect(self.show_result)
        self.task.finished.connect(self.finish_processing)
        self.progress.setRange(0, len(self.items))
        self.progress.setValue(0)
        self.cancel.setEnabled(True)
        self.summary.setText(self.tr("正在处理图片…"))
        self.refresh_controls()
        self.task.start()

    def cancel_conversion(self) -> None:
        if self.task is not None:
            self.task.cancel()
            self.cancel.setEnabled(False)
            self.summary.setText(self.tr("正在取消…"))

    def show_current_file(self, path: Path) -> None:
        self.set_status(self.items[path], self.tr("正在处理"), "text")
        if self.task is not None and not self.task.cancellation.is_set():
            self.summary.setText(
                self.tr("正在处理 {} · 已完成 {}/{} · {} {}").format(
                    path.name,
                    len(self.results),
                    len(self.items),
                    self.failure_label(),
                    self.failure_count(),
                )
            )

    def show_result(self, path: Path, result: TaskResult[ImageResult | CompressionResult]) -> None:
        self.results[path] = result
        row = self.items[path]
        if result.output:
            if isinstance(result.output, CompressionResult):
                for column, count in (
                    (1, result.output.original_bytes),
                    (2, result.output.output_bytes),
                ):
                    row.setText(column, _file_size_text(count))
                    row.setToolTip(column, self.tr("{:,} 字节").format(count))
            else:
                row.setText(1, "{} × {}".format(*result.output.original_size))
                row.setText(2, "{} × {}".format(*result.output.output_size))
            self.set_status(row, self.tr("已完成"), "success", str(result.output.path))
        elif result.error:
            status = (
                self.tr("未压缩")
                if isinstance(self.settings, CompressionSettings)
                else self.tr("处理失败")
            )
            self.set_status(row, status, "error", result.error)
        else:
            self.set_status(row, self.tr("已取消"), "muted")
        self.progress.setValue(len(self.results))
        self.refresh_selection()

    def finish_processing(self) -> None:
        task, self.task = self.task, None
        task.deleteLater()
        preferred = next(
            (path for path, result in self.results.items() if result.output),
            next(iter(self.results), None),
        )
        if preferred is not None:
            self.files.setCurrentItem(self.items[preferred])
        self.show_summary()
        self.refresh_controls()
        if self.closing:
            self.window().close()

    def failure_count(self) -> int:
        return sum(result.error is not None for result in self.results.values())

    def failure_label(self) -> str:
        return (
            self.tr("未压缩") if isinstance(self.settings, CompressionSettings) else self.tr("失败")
        )

    def show_summary(self) -> None:
        if self.results:
            self.summary.setText(
                self.tr("成功 {} / {} · {} {} · 取消 {}").format(
                    sum(result.output is not None for result in self.results.values()),
                    len(self.items),
                    self.failure_label(),
                    self.failure_count(),
                    sum(result.cancelled for result in self.results.values()),
                )
            )
        else:
            self.summary.setText(self.tr("等待处理") if self.items else self.tr("等待添加图片"))

    def refresh_controls(self) -> None:
        directory = self.destination or preferred_output(self)
        path = str(directory) if directory is not None else ""
        self.folder_text.setText(path or self.tr("原图片所在文件夹"))
        self.folder_text.setToolTip(path)
        self.folder_text.setCursorPosition(0)
        active = self.task is not None
        self.drop.setEnabled(not active)
        self.settings.setEnabled(not active)
        self.clear.setEnabled(bool(self.items) and not active)
        self.choose_folder.setEnabled(not active)
        self.reset_folder.setVisible(self.destination is not None)
        self.reset_folder.setEnabled(not active)
        self.start.setEnabled(bool(self.items) and not active)
        self.cancel.setVisible(active)
        self.progress.setVisible(active)
        self.file_count.setText(self.tr("图片（{}）").format(len(self.items)))
        self.refresh_selection()

    def selected_result(self) -> TaskResult[ImageResult | CompressionResult] | None:
        row = self.files.currentItem()
        if row is not None and row.isSelected():
            return self.results.get(Path(row.data(0, PATH_ROLE)))
        return None

    def refresh_selection(self) -> None:
        self.remove.setEnabled(bool(self.files.selectedItems()) and self.task is None)
        result = self.selected_result()
        output = result.output if result else None
        self.open_file.setVisible(output is not None)
        self.open_folder.setVisible(output is not None)
        if isinstance(output, CompressionResult):
            description = self.tr("体积减少 {:.2f}% · {} × {} → {} × {} 像素").format(
                output.reduction_percent, *output.original_size, *output.output_size
            )
        elif output:
            description = self.tr("已保存为 {}").format(output.path.name)
        else:
            description = (result and result.error) or ""
        self.detail.setText(description)
        self.detail.setToolTip(str(output.path) if output else "")

    def open_result(self, folder: bool) -> None:
        result = self.selected_result()
        if result is None or result.output is None:
            return
        path = result.output.path
        target = path.parent if folder else path
        if not target.exists() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(target))):
            self.detail.setText(self.tr("无法打开。文件可能已被移动，或系统没有可用的打开方式。"))

    @staticmethod
    def set_status(row: QTreeWidgetItem, status: str, color: str, detail: str = "") -> None:
        row.setText(3, status)
        row.setToolTip(3, detail)
        set_status_color(row, 3, color)
