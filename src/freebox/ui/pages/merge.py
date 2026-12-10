from functools import partial
from pathlib import Path
from threading import Event

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QProgressBar,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from freebox.core.task_manager import BatchTask, OperationTask, ProgressCallback, TaskResult
from freebox.tools.pdf.merge import MERGE_TOOL, MergeResult, merge_pdfs
from freebox.tools.pdf.source import PdfInfo, inspect_pdf
from freebox.ui.preferences import preferred_output
from freebox.ui.widgets import DropArea, button, icon_badge, label, tool_badge

PATH_ROLE = Qt.ItemDataRole.UserRole


class MergePage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.items: dict[Path, QTreeWidgetItem] = {}
        self.inspected: dict[Path, PdfInfo] = {}
        self.destination: Path | None = None
        self.result: MergeResult | None = None
        self.task: BatchTask[PdfInfo] | OperationTask[MergeResult] | None = None
        self.closing = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 24, 34, 28)
        layout.setSpacing(14)

        heading = QHBoxLayout()
        heading.setSpacing(14)
        heading.addWidget(tool_badge(MERGE_TOOL, 56))
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label(self.tr("PDF 合并"), "PageTitle"))
        titles.addWidget(label(self.tr(MERGE_TOOL.description), "Muted"))
        heading.addLayout(titles, 1)
        layout.addLayout(heading)

        self.drop = DropArea()
        drop = QHBoxLayout(self.drop)
        drop.setContentsMargins(20, 17, 20, 17)
        drop.setSpacing(14)
        drop.addWidget(icon_badge("upload", 46))
        hint = QVBoxLayout()
        hint.setSpacing(3)
        hint.addWidget(label(self.tr("拖入 PDF 文件"), "SectionTitle"))
        hint.addWidget(label(self.tr("添加后可在列表中拖动文件，调整合并顺序。"), "Muted"))
        drop.addLayout(hint, 1)
        choose = button(self.tr("选择文件"))
        choose.clicked.connect(self.choose_files)
        drop.addWidget(choose)
        self.drop.files_dropped.connect(self.add_files)
        layout.addWidget(self.drop)

        actions = QHBoxLayout()
        self.file_count = label("", "SectionTitle")
        actions.addWidget(self.file_count, 1)
        self.up = button(self.tr("上移"), "Quiet")
        self.up.clicked.connect(partial(self.move_selected, -1))
        self.down = button(self.tr("下移"), "Quiet")
        self.down.clicked.connect(partial(self.move_selected, 1))
        self.remove = button(self.tr("移除所选"), "Quiet")
        self.remove.clicked.connect(self.remove_selected)
        for action in (self.up, self.down, self.remove):
            actions.addWidget(action)
        layout.addLayout(actions)

        self.files = QTreeWidget(objectName="FileList")
        self.files.setAccessibleName(self.tr("PDF 合并顺序"))
        self.files.setRootIsDecorated(False)
        self.files.setUniformRowHeights(True)
        self.files.setMinimumHeight(98)
        self.files.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.files.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.files.setDropIndicatorShown(True)
        self.files.setHeaderLabels(
            [self.tr("文件名"), self.tr("大小"), self.tr("页数"), self.tr("状态")]
        )
        self.files.header().setStretchLastSection(False)
        self.files.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column, width in ((1, 96), (2, 70), (3, 110)):
            self.files.header().setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
            self.files.setColumnWidth(column, width)
        self.files.itemSelectionChanged.connect(self.refresh_selection)
        layout.addWidget(self.files, 1)

        target = QFrame(objectName="Panel")
        target_layout = QVBoxLayout(target)
        target_layout.setContentsMargins(14, 9, 14, 9)
        target_layout.setSpacing(5)
        save = QHBoxLayout()
        save.addWidget(label(self.tr("保存为"), "SectionTitle"))
        self.filename = QLineEdit(self.tr("合并结果.pdf"))
        self.filename.setAccessibleName(self.tr("输出文件名"))
        self.filename.textChanged.connect(self.refresh_controls)
        save.addWidget(self.filename, 1)
        self.change_output = button(self.tr("选择位置"))
        self.change_output.clicked.connect(self.choose_output)
        save.addWidget(self.change_output)
        target_layout.addLayout(save)
        self.destination_hint = label(self.tr("保存到列表中第一个文件所在的文件夹"), "Muted")
        self.destination_hint.setWordWrap(True)
        target_layout.addWidget(self.destination_hint)
        layout.addWidget(target)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setFixedHeight(5)
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress)
        footer = QHBoxLayout()
        self.summary = label(self.tr("请至少添加两个 PDF 文件"), "SectionTitle")
        self.summary.setWordWrap(True)
        footer.addWidget(self.summary, 1)
        self.cancel = button(self.tr("取消"))
        self.cancel.clicked.connect(self.cancel_conversion)
        footer.addWidget(self.cancel)
        self.start = button(self.tr("开始合并"), "Primary")
        self.start.clicked.connect(self.start_merge)
        footer.addWidget(self.start)
        layout.addLayout(footer)

        result_row = QHBoxLayout()
        self.detail = label("", "Muted")
        self.detail.setWordWrap(True)
        result_row.addWidget(self.detail, 1)
        self.open_file = button(self.tr("打开 PDF"), "Quiet")
        self.open_file.clicked.connect(partial(self.open_result, False))
        result_row.addWidget(self.open_file)
        self.open_folder = button(self.tr("打开文件夹"), "Quiet")
        self.open_folder.clicked.connect(partial(self.open_result, True))
        result_row.addWidget(self.open_folder)
        layout.addLayout(result_row)

        shortcut = QShortcut(QKeySequence.StandardKey.Open, self)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self.choose_files)
        self.refresh_controls()

    def choose_files(self) -> None:
        if self.task is None:
            filenames, _ = QFileDialog.getOpenFileNames(
                self, self.tr("选择 PDF 文件"), "", self.tr("PDF 文件 (*.pdf)")
            )
            self.add_files(filenames)

    def add_files(self, filenames: list[str]) -> None:
        if self.task is not None or not filenames:
            return
        new_paths = []
        for filename in filenames:
            path = Path(filename).absolute()
            if path.suffix.lower() not in MERGE_TOOL.formats or path in self.items:
                continue
            row = QTreeWidgetItem([path.name, "", "", self.tr("读取中")])
            row.setFlags(row.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)
            row.setSizeHint(0, QSize(0, 34))
            row.setData(0, PATH_ROLE, str(path))
            row.setToolTip(0, str(path))
            self.items[path] = row
            self.files.addTopLevelItem(row)
            new_paths.append(path)
        if not new_paths:
            self.summary.setText(self.tr("请选择尚未添加的 PDF 文件。"))
            return

        self.result = None
        self.summary.setText(self.tr("正在读取 PDF 文件…"))
        self.task = BatchTask(tuple(new_paths), inspect_pdf, self)
        self.task.file_finished.connect(self.show_inspection)
        self.task.finished.connect(self.finish_inspection)
        self.start_task()

    def show_inspection(self, path: Path, result: TaskResult[PdfInfo]) -> None:
        row = self.items[path]
        if result.output:
            self.inspected[path] = result.output
            size = result.output.size
            unit = f"{size / 2**20:.1f} MB" if size >= 2**20 else f"{size / 1024:.1f} KB"
            row.setText(1, unit)
            row.setText(2, str(result.output.pages))
            row.setText(3, self.tr("就绪"))
        else:
            row.setText(3, self.tr("已取消") if result.cancelled else self.tr("无法读取"))
            row.setToolTip(3, result.error or self.tr("请移除后重新添加此文件。"))
        self.refresh_selection()

    def finish_inspection(self) -> None:
        self.show_ready_message()
        self.finish_task()

    def remove_selected(self) -> None:
        for row in self.files.selectedItems():
            path = Path(row.data(0, PATH_ROLE))
            self.items.pop(path)
            self.inspected.pop(path, None)
            self.files.takeTopLevelItem(self.files.indexOfTopLevelItem(row))
        self.result = None
        self.show_ready_message()
        self.refresh_controls()

    def move_selected(self, direction: int) -> None:
        row = self.files.indexOfTopLevelItem(self.files.currentItem())
        target = row + direction
        if row >= 0 and 0 <= target < self.files.topLevelItemCount():
            item = self.files.takeTopLevelItem(row)
            self.files.insertTopLevelItem(target, item)
            self.files.setCurrentItem(item)
            self.refresh_selection()

    def choose_output(self) -> None:
        directory = self.destination or preferred_output(
            self, self.ordered_sources()[0].parent if self.items else Path.home()
        )
        selected, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("选择保存位置和文件名"),
            str(directory / self.filename.text()),
            self.tr("PDF 文件 (*.pdf)"),
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if selected:
            path = Path(selected)
            self.destination = path.parent
            self.filename.setText(path.name)
            self.refresh_controls()

    def ordered_sources(self) -> tuple[Path, ...]:
        return tuple(
            Path(self.files.topLevelItem(row).data(0, PATH_ROLE))
            for row in range(self.files.topLevelItemCount())
        )

    def start_merge(self) -> None:
        if self.task is not None or len(self.inspected) != len(self.items) or len(self.items) < 2:
            return
        filename = self.filename.text().strip()
        if not filename:
            return
        if not filename.lower().endswith(".pdf"):
            filename += ".pdf"
        sources = self.ordered_sources()
        destination = self.destination or preferred_output(self, sources[0].parent)

        def merge(cancellation: Event, report_progress: ProgressCallback) -> MergeResult:
            return merge_pdfs(sources, destination, filename, cancellation, report_progress)

        self.result = None
        self.summary.setText(self.tr("正在合并 PDF…"))
        self.task = OperationTask(merge, self)
        self.task.progress.connect(self.show_progress)
        self.task.result_ready.connect(self.show_merge_result)
        self.task.finished.connect(self.finish_task)
        self.start_task()

    def start_task(self) -> None:
        self.cancel.setEnabled(True)
        self.refresh_controls()
        self.task.start()

    def cancel_conversion(self) -> None:
        if self.task is not None:
            self.task.cancel()
            self.cancel.setEnabled(False)
            self.summary.setText(self.tr("正在取消…"))

    def show_progress(self, path: Path, completed: int, total: int) -> None:
        if not self.task.cancellation.is_set():
            self.summary.setText(self.tr("正在合并 {} · {}/{}").format(path.name, completed, total))

    def show_merge_result(self, result: TaskResult[MergeResult]) -> None:
        self.result = result.output
        if self.result:
            self.summary.setText(self.tr("已合并 · 共 {} 页").format(self.result.pages))
        else:
            self.summary.setText(result.error or self.tr("已取消合并"))

    def finish_task(self) -> None:
        task, self.task = self.task, None
        task.deleteLater()
        self.refresh_controls()
        if self.closing:
            self.window().close()

    def show_ready_message(self) -> None:
        if len(self.inspected) != len(self.items):
            self.summary.setText(self.tr("请选中无法读取的文件查看原因，移除后可继续合并。"))
        elif len(self.items) >= 2:
            self.summary.setText(self.tr("待合并 {} 份文件").format(len(self.items)))
        else:
            self.summary.setText(self.tr("请至少添加两个 PDF 文件"))

    def refresh_controls(self) -> None:
        folder = self.destination or preferred_output(self)
        path = str(folder) if folder is not None else ""
        self.destination_hint.setText(path or self.tr("保存到列表中第一个文件所在的文件夹"))
        self.destination_hint.setToolTip(path)
        active = self.task is not None
        self.drop.setEnabled(not active)
        self.files.setDragEnabled(not active)
        self.filename.setEnabled(not active)
        self.change_output.setEnabled(not active)
        ready = len(self.inspected) == len(self.items) and len(self.items) >= 2
        self.start.setEnabled(not active and ready and bool(self.filename.text().strip()))
        self.cancel.setVisible(active)
        self.progress.setVisible(active)
        self.file_count.setText(self.tr("文件（{}）").format(len(self.items)))
        self.open_file.setVisible(self.result is not None and not active)
        self.open_folder.setVisible(self.result is not None and not active)
        self.refresh_selection()

    def refresh_selection(self) -> None:
        selected = self.files.selectedItems()
        active = self.task is not None
        self.remove.setEnabled(bool(selected) and not active)
        row = self.files.indexOfTopLevelItem(selected[0]) if len(selected) == 1 else -1
        self.up.setEnabled(not active and row > 0)
        self.down.setEnabled(not active and 0 <= row < len(self.items) - 1)
        text = selected[0].toolTip(3) if len(selected) == 1 else ""
        if not text and self.result is not None:
            text = self.tr("已保存为 {}").format(self.result.path.name)
        self.detail.setText(text)

    def open_result(self, folder: bool) -> None:
        if self.result is None:
            return
        path = self.result.path.parent if folder else self.result.path
        if not path.exists() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.detail.setText(self.tr("无法打开。文件可能已被移动，或系统没有可用的打开方式。"))
