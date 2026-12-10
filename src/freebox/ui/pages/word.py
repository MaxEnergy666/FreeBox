from functools import partial
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QKeySequence, QShortcut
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

from freebox.core.task_manager import BatchTask, TaskResult
from freebox.tools.document.word_to_pdf import WORD_TOOL, convert_word, find_engine
from freebox.ui.preferences import preferred_output
from freebox.ui.widgets import DropArea, button, icon_badge, label, tool_badge


class WordPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.engine = find_engine()
        self.destination: Path | None = None
        self.items: dict[Path, QTreeWidgetItem] = {}
        self.results: dict[Path, TaskResult[Path]] = {}
        self.task: BatchTask[Path] | None = None
        self.closing = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 24, 34, 28)
        layout.setSpacing(14)

        title_row = QHBoxLayout()
        title_row.setSpacing(14)
        title_row.addWidget(tool_badge(WORD_TOOL, 56))
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label(self.tr("Word 转 PDF"), "PageTitle"))
        titles.addWidget(label(self.tr("转换 DOC、DOCX 文档，保留原始文件。"), "Muted"))
        title_row.addLayout(titles, 1)
        self.engine_status = label("", "StatusPill")
        title_row.addWidget(self.engine_status, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addLayout(title_row)

        self.drop = DropArea()
        drop_layout = QHBoxLayout(self.drop)
        drop_layout.setContentsMargins(20, 17, 20, 17)
        drop_layout.setSpacing(14)
        drop_layout.addWidget(icon_badge("upload", 46))
        drop_titles = QVBoxLayout()
        drop_titles.setSpacing(3)
        drop_titles.addWidget(label(self.tr("拖入 Word 文件"), "SectionTitle"))
        drop_titles.addWidget(label(self.tr("支持 DOC 和 DOCX，可一次添加多个"), "Muted"))
        drop_layout.addLayout(drop_titles, 1)
        self.choose = button(self.tr("选择文件"))
        self.choose.clicked.connect(self.choose_files)
        self.drop.files_dropped.connect(self.add_files)
        drop_layout.addWidget(self.choose)
        layout.addWidget(self.drop)

        file_actions = QHBoxLayout()
        self.file_count = label(self.tr("待转换文件"), "SectionTitle")
        file_actions.addWidget(self.file_count, 1)
        self.remove = button(self.tr("移除所选"), "Quiet")
        self.remove.clicked.connect(self.remove_selected)
        file_actions.addWidget(self.remove)
        self.clear = button(self.tr("清空"), "Quiet")
        self.clear.clicked.connect(self.clear_files)
        file_actions.addWidget(self.clear)
        layout.addLayout(file_actions)

        self.files = QTreeWidget()
        self.files.setObjectName("FileList")
        self.files.setAccessibleName(self.tr("待转换文件"))
        self.files.setRootIsDecorated(False)
        self.files.setUniformRowHeights(True)
        self.files.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.files.setHeaderLabels([self.tr("文件名"), self.tr("状态")])
        self.files.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.files.header().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.files.setColumnWidth(1, 142)
        self.files.setMinimumHeight(98)
        self.files.itemSelectionChanged.connect(self.refresh_selection)
        layout.addWidget(self.files, 1)

        folder = QFrame(objectName="Panel")
        folder_layout = QHBoxLayout(folder)
        folder_layout.setContentsMargins(14, 9, 14, 9)
        folder_layout.addWidget(label(self.tr("保存位置"), "SectionTitle"))
        self.folder_text = QLineEdit(self.tr("原文件所在文件夹"))
        self.folder_text.setReadOnly(True)
        self.folder_text.setAccessibleName(self.tr("保存位置"))
        folder_layout.addWidget(self.folder_text, 1)
        self.choose_folder = button(self.tr("更改"))
        self.choose_folder.clicked.connect(self.select_folder)
        folder_layout.addWidget(self.choose_folder)
        self.reset_folder = button(self.tr("恢复默认"), "Quiet")
        self.reset_folder.clicked.connect(self.use_original_folder)
        folder_layout.addWidget(self.reset_folder)
        layout.addWidget(folder)

        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 0)
        self.progress.setFixedHeight(5)
        self.progress.hide()
        layout.addWidget(self.progress)

        action_row = QHBoxLayout()
        self.summary = label(self.tr("等待添加文件"), "SectionTitle")
        self.summary.setWordWrap(True)
        action_row.addWidget(self.summary, 1)
        self.cancel = button(self.tr("取消"), "Secondary")
        self.cancel.clicked.connect(self.cancel_conversion)
        self.cancel.hide()
        action_row.addWidget(self.cancel)
        self.start = button(self.tr("开始转换"), "Primary")
        self.start.clicked.connect(self.start_conversion)
        action_row.addWidget(self.start)
        layout.addLayout(action_row)

        result_row = QHBoxLayout()
        self.note = self.tr("复杂排版遇到缺失字体时，转换后可能略有差异。")
        self.detail = label(self.note, "Muted")
        self.detail.setWordWrap(True)
        result_row.addWidget(self.detail, 1)
        self.open_file = button(self.tr("打开 PDF"), "Quiet")
        self.open_file.clicked.connect(partial(self.open_output, False))
        result_row.addWidget(self.open_file)
        self.open_folder = button(self.tr("打开文件夹"), "Quiet")
        self.open_folder.clicked.connect(partial(self.open_output, True))
        result_row.addWidget(self.open_folder)
        layout.addLayout(result_row)

        shortcut = QShortcut(QKeySequence.StandardKey.Open, self)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self.choose_files)
        self.refresh_controls()

    def choose_files(self) -> None:
        if self.task is None:
            paths, _ = QFileDialog.getOpenFileNames(
                self, self.tr("选择 Word 文件"), "", self.tr("Word 文件 (*.doc *.docx)")
            )
            self.add_files(paths)

    def add_files(self, filenames: list[str]) -> None:
        if self.task is not None or not filenames:
            return
        skipped = 0
        for filename in filenames:
            path = Path(filename).absolute()
            if path.suffix.lower() not in WORD_TOOL.formats:
                skipped += 1
                continue
            if path not in self.items:
                row = QTreeWidgetItem([path.name, self.tr("等待处理")])
                row.setData(0, Qt.ItemDataRole.UserRole, str(path))
                row.setToolTip(0, str(path))
                row.setSizeHint(0, QSize(0, 34))
                self.items[path] = row
                self.files.addTopLevelItem(row)
        self.refresh_controls()
        self.summary.setText(
            self.tr("已跳过 {} 个非 Word 文件").format(skipped)
            if skipped
            else self.tr("已添加 {} 个文件").format(len(self.items))
        )

    def remove_selected(self) -> None:
        for row in self.files.selectedItems():
            path = Path(row.data(0, Qt.ItemDataRole.UserRole))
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

    def select_folder(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self,
            self.tr("选择 PDF 保存文件夹"),
            str(self.destination or preferred_output(self) or ""),
        )
        if selected:
            self.destination = Path(selected)
            self.refresh_controls()

    def use_original_folder(self) -> None:
        self.destination = None
        self.refresh_controls()

    def refresh_controls(self) -> None:
        directory = self.destination or preferred_output(self)
        path = str(directory) if directory is not None else ""
        self.folder_text.setText(path or self.tr("原文件所在文件夹"))
        self.folder_text.setToolTip(path)
        self.folder_text.setCursorPosition(0)
        active = self.task is not None
        self.drop.setEnabled(not active)
        self.clear.setEnabled(bool(self.items) and not active)
        self.choose_folder.setEnabled(not active)
        self.reset_folder.setVisible(self.destination is not None)
        self.reset_folder.setEnabled(not active)
        self.start.setEnabled(bool(self.items) and self.engine is not None and not active)
        self.cancel.setVisible(active)
        self.progress.setVisible(active)
        self.file_count.setText(self.tr("待转换文件（{}）").format(len(self.items)))
        self.engine_status.setText(
            self.tr("转换组件就绪") if self.engine else self.tr("缺少转换组件")
        )
        self.refresh_selection()

    def selected_result(self) -> TaskResult[Path] | None:
        row = self.files.currentItem()
        if row is None or not row.isSelected():
            return None
        return self.results.get(Path(row.data(0, Qt.ItemDataRole.UserRole)))

    def refresh_selection(self) -> None:
        self.remove.setEnabled(bool(self.files.selectedItems()) and self.task is None)
        result = self.selected_result()
        has_output = result is not None and result.output is not None
        self.open_file.setVisible(has_output)
        self.open_folder.setVisible(has_output)
        if has_output:
            self.detail.setText(self.tr("已保存为 {}").format(result.output.name))
            self.detail.setToolTip(str(result.output))
        else:
            missing = self.tr("请解压 FreeBox 的完整目录后重新打开。")
            self.detail.setText(
                (result and result.error) or (self.note if self.engine else missing)
            )
            self.detail.setToolTip("")

    def start_conversion(self) -> None:
        if not self.items or not self.engine or self.task is not None:
            return
        self.results.clear()
        for row in self.items.values():
            self.set_row_status(row, self.tr("等待处理"), "#50656c")
        destination = self.destination or preferred_output(self)
        process_file = partial(convert_word, engine=self.engine, output_dir=destination)
        self.task = BatchTask(tuple(self.items), process_file, self)
        self.task.file_started.connect(self.show_current_file)
        self.task.file_finished.connect(self.show_result)
        self.task.finished.connect(self.finish_conversion)
        self.cancel.setEnabled(True)
        self.refresh_controls()
        self.show_summary()
        self.task.start()

    def cancel_conversion(self) -> None:
        if self.task is not None:
            self.task.cancel()
            self.cancel.setEnabled(False)
            self.summary.setText(self.tr("正在取消…"))

    def show_current_file(self, path: Path) -> None:
        self.set_row_status(self.items[path], self.tr("正在转换…"), "#116d63")
        if not self.task.cancellation.is_set():
            self.summary.setText(
                self.tr("正在转换 {} · {}/{} · 失败 {}").format(
                    path.name, len(self.results), len(self.items), self.failure_count()
                )
            )

    def show_result(self, path: Path, result: TaskResult[Path]) -> None:
        self.results[path] = result
        row = self.items[path]
        if result.output:
            self.set_row_status(row, self.tr("已完成"), "#116d63")
            row.setToolTip(1, str(result.output))
        elif result.error:
            self.set_row_status(row, self.tr("转换失败"), "#a13935")
            row.setToolTip(1, result.error)
        else:
            self.set_row_status(row, self.tr("已取消"), "#50656c")
        if not self.task.cancellation.is_set():
            self.show_summary()
        self.refresh_selection()

    def failure_count(self) -> int:
        return sum(result.error is not None for result in self.results.values())

    def show_summary(self) -> None:
        if self.results:
            succeeded = sum(result.output is not None for result in self.results.values())
            cancelled = sum(result.cancelled for result in self.results.values())
            self.summary.setText(
                self.tr("成功 {} / {} · 失败 {} · 取消 {}").format(
                    succeeded, len(self.items), self.failure_count(), cancelled
                )
            )
        else:
            self.summary.setText(self.tr("等待转换") if self.items else self.tr("等待添加文件"))

    def finish_conversion(self) -> None:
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

    def open_output(self, folder: bool) -> None:
        result = self.selected_result()
        if result is None or result.output is None:
            return
        target = result.output.parent if folder else result.output
        if not target.exists() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(target))):
            self.detail.setText(self.tr("无法打开。文件可能已被移动，或系统没有可用的打开方式。"))

    @staticmethod
    def set_row_status(row: QTreeWidgetItem, text: str, color: str) -> None:
        row.setText(1, text)
        row.setToolTip(1, "")
        row.setForeground(1, QColor(color))
