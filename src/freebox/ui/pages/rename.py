from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QSpinBox,
    QStackedWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from freebox.core.task_manager import BatchTask, OperationTask, TaskResult
from freebox.tools.file.rename import (
    RENAME_TOOL,
    RenameEntry,
    RenameMode,
    RenameRule,
    preview_renames,
    rename_file,
)
from freebox.ui.widgets import DropArea, button, label, tool_badge


class RenamePage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.task: OperationTask[list[RenameEntry]] | BatchTask[Path] | None = None
        self.closing = False
        self.rows: dict[Path, QTreeWidgetItem] = {}
        self.ready: dict[Path, RenameEntry] = {}
        self.succeeded = self.failed = self.cancelled = 0
        self.has_preview = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 24, 34, 28)
        layout.setSpacing(14)
        heading = QHBoxLayout()
        heading.setSpacing(14)
        heading.addWidget(tool_badge(RENAME_TOOL, 56))
        titles = QVBoxLayout()
        titles.addWidget(label(self.tr(RENAME_TOOL.title), "PageTitle"))
        titles.addWidget(label(self.tr("只修改文件名，文件内容和扩展名保持原样。"), "Muted"))
        heading.addLayout(titles, 1)
        layout.addLayout(heading)

        self.drop = DropArea()
        self.drop.files_dropped.connect(self.add_files)
        source_row = QHBoxLayout(self.drop)
        source_row.setContentsMargins(14, 9, 14, 9)
        source_row.addWidget(label(self.tr("拖入文件，或从电脑选择"), "SectionTitle"), 1)
        self.choose = button(self.tr("选择文件"))
        self.choose.clicked.connect(self.choose_files)
        source_row.addWidget(self.choose)
        layout.addWidget(self.drop)

        self.rules = QFrame(objectName="Panel")
        rule_row = QHBoxLayout(self.rules)
        rule_row.setContentsMargins(14, 9, 14, 9)
        self.mode = QComboBox()
        self.mode.setAccessibleName(self.tr("改名方式"))
        for mode, title in (
            (RenameMode.PREFIX, self.tr("添加前缀")),
            (RenameMode.SUFFIX, self.tr("添加后缀")),
            (RenameMode.NUMBER, self.tr("添加编号")),
            (RenameMode.REPLACE, self.tr("替换文字")),
        ):
            self.mode.addItem(title, mode)
        rule_row.addWidget(self.mode)
        self.rule_fields = QStackedWidget()
        self.affix = QLineEdit()
        self.rule_fields.addWidget(self.affix)
        number_fields = QWidget()
        number_row = QHBoxLayout(number_fields)
        number_row.setContentsMargins(0, 0, 0, 0)
        number_row.addWidget(label(self.tr("起始编号"), "Muted"))
        self.number = QSpinBox()
        self.number.setRange(1, 999_999)
        self.number.setAccessibleName(self.tr("起始编号"))
        number_row.addWidget(self.number)
        number_row.addWidget(label(self.tr("编号示例 _001"), "Muted"), 1)
        self.rule_fields.addWidget(number_fields)
        replace_fields = QWidget()
        replace_row = QHBoxLayout(replace_fields)
        replace_row.setContentsMargins(0, 0, 0, 0)
        self.old_text = QLineEdit()
        self.new_text = QLineEdit()
        for field, name in (
            (self.old_text, self.tr("要替换的文字")),
            (self.new_text, self.tr("替换为（可留空）")),
        ):
            field.setAccessibleName(name)
            field.setPlaceholderText(name)
            replace_row.addWidget(field)
        self.rule_fields.addWidget(replace_fields)
        rule_row.addWidget(self.rule_fields, 1)
        layout.addWidget(self.rules)

        files_row = QHBoxLayout()
        files_row.addWidget(label(self.tr("文件列表"), "SectionTitle"), 1)
        self.remove = button(self.tr("移出所选"), "Quiet")
        self.remove.clicked.connect(self.remove_selected)
        files_row.addWidget(self.remove)
        self.clear = button(self.tr("清空列表"), "Quiet")
        self.clear.clicked.connect(self.clear_files)
        files_row.addWidget(self.clear)
        layout.addLayout(files_row)
        self.files = QTreeWidget(objectName="FileList")
        self.files.setAccessibleName(self.tr("重命名预览与结果"))
        self.files.setRootIsDecorated(False)
        self.files.setUniformRowHeights(True)
        self.files.setHeaderLabels([self.tr("原文件名"), self.tr("新文件名"), self.tr("状态")])
        self.files.header().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.files.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.files.itemSelectionChanged.connect(self.refresh_controls)
        layout.addWidget(self.files, 1)

        self.progress = QProgressBar()
        self.progress.setFixedHeight(5)
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress)
        self.summary = label("", "SectionTitle")
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)

        footer = QHBoxLayout()
        footer.addStretch()
        self.cancel = button(self.tr("停止处理"))
        self.cancel.clicked.connect(self.cancel_conversion)
        footer.addWidget(self.cancel)
        self.preview = button(self.tr("预览改名"))
        self.preview.clicked.connect(self.preview_names)
        footer.addWidget(self.preview)
        self.apply = button(self.tr("开始改名"), "Primary")
        self.apply.clicked.connect(self.confirm_rename)
        footer.addWidget(self.apply)
        layout.addLayout(footer)

        self.mode.currentIndexChanged.connect(self.change_mode)
        for field in (self.affix, self.old_text, self.new_text):
            field.textChanged.connect(self.invalidate_preview)
        self.number.valueChanged.connect(self.invalidate_preview)
        shortcut = QShortcut(QKeySequence.StandardKey.Open, self)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self.choose_files)
        self.change_mode()

    def choose_files(self) -> None:
        if self.task is not None:
            return
        default = next(iter(self.rows)).parent if self.rows else Path.home()
        selected, _ = QFileDialog.getOpenFileNames(
            self, self.tr("选择要重命名的文件"), str(default)
        )
        self.add_files(selected)

    def add_files(self, paths: list[str]) -> None:
        if self.task is not None or not paths:
            return
        for filename in paths:
            path = Path(filename).absolute()
            if path in self.rows:
                continue
            row = QTreeWidgetItem([path.name])
            row.setToolTip(0, str(path))
            self.files.addTopLevelItem(row)
            self.rows[path] = row
        self.invalidate_preview()

    def remove_selected(self) -> None:
        for path, row in tuple(self.rows.items()):
            if row.isSelected():
                self.files.takeTopLevelItem(self.files.indexOfTopLevelItem(row))
                del self.rows[path]
        self.invalidate_preview()

    def clear_files(self) -> None:
        self.rows.clear()
        self.files.clear()
        self.invalidate_preview()

    def change_mode(self) -> None:
        mode = self.mode.currentData()
        if mode == RenameMode.NUMBER:
            self.rule_fields.setCurrentIndex(1)
        elif mode == RenameMode.REPLACE:
            self.rule_fields.setCurrentIndex(2)
        else:
            text = self.tr("前缀文字") if mode == RenameMode.PREFIX else self.tr("后缀文字")
            self.affix.setAccessibleName(text)
            self.affix.setPlaceholderText(text)
            self.rule_fields.setCurrentIndex(0)
        self.invalidate_preview()

    def rule(self) -> RenameRule:
        mode = self.mode.currentData()
        text = self.old_text.text() if mode == RenameMode.REPLACE else self.affix.text()
        return RenameRule(mode, text, self.new_text.text(), self.number.value())

    def invalidate_preview(self) -> None:
        self.ready.clear()
        if self.has_preview:
            for path, row in self.rows.items():
                row.setText(0, path.name)
                row.setToolTip(0, str(path))
                for column in (1, 2):
                    row.setText(column, "")
                    row.setToolTip(column, "")
        self.has_preview = False
        message = self.tr("已添加 {} 个文件。请设置规则并预览。").format(len(self.rows))
        self.summary.setText(message if self.rows else self.tr("请选择要重命名的文件。"))
        self.refresh_controls()

    def preview_names(self) -> None:
        if self.task is not None or not self.rows:
            return
        self.invalidate_preview()
        paths, rule = tuple(self.rows), self.rule()
        self.summary.setText(self.tr("正在检查文件名…"))
        self.progress.setRange(0, 0)
        self.task = OperationTask(
            lambda cancel, progress: preview_renames(paths, rule, cancel), self
        )
        self.task.result_ready.connect(self.show_preview)
        self.start_task()

    def show_preview(self, result: TaskResult[list[RenameEntry]]) -> None:
        if result.output is None:
            self.summary.setText(result.error or self.tr("已取消预览。"))
            return
        self.has_preview = True
        blocked = 0
        for entry in result.output:
            row = self.rows[entry.source]
            row.setText(1, entry.name)
            row.setToolTip(1, entry.name)
            if entry.ready:
                self.ready[entry.source] = entry
                self.set_status(row, self.tr("可改名"))
            else:
                blocked += bool(entry.issue)
                self.set_status(row, entry.issue or self.tr("名称不变"))
        unchanged = len(result.output) - len(self.ready) - blocked
        self.summary.setText(
            self.tr("可改名 {} 个 · 冲突或无效 {} 个 · 名称不变 {} 个").format(
                len(self.ready), blocked, unchanged
            )
        )

    def confirm_rename(self) -> None:
        if self.task is not None or not self.ready:
            return
        dialog = QMessageBox(self)
        dialog.setWindowTitle(self.tr("确认批量重命名"))
        dialog.setText(self.tr("确认在原文件夹内重命名 {} 个文件？").format(len(self.ready)))
        dialog.setInformativeText(
            self.tr("有问题的文件会跳过。执行中停止时，已经改好的名称会保留。")
        )
        proceed = dialog.addButton(self.tr("确认改名"), QMessageBox.ButtonRole.AcceptRole)
        back = dialog.addButton(self.tr("取消"), QMessageBox.ButtonRole.RejectRole)
        dialog.setDefaultButton(back)
        dialog.setEscapeButton(back)
        dialog.exec()
        if dialog.clickedButton() != proceed:
            self.summary.setText(self.tr("已取消确认，文件名未更改。"))
            return

        entries = self.ready.copy()
        self.succeeded = self.failed = self.cancelled = 0
        self.progress.setRange(0, len(entries))
        self.progress.setValue(0)
        self.summary.setText(self.tr("正在重命名…"))
        self.task = BatchTask(
            tuple(entries), lambda path, cancel: rename_file(entries[path], cancel), self
        )
        self.task.file_finished.connect(self.show_result)
        self.start_task()

    def show_result(self, source: Path, result: TaskResult[Path]) -> None:
        row = self.rows[source]
        if result.output is not None:
            self.succeeded += 1
            # Keep the original name visible in this result, but use the current path for retries.
            row.setData(0, Qt.ItemDataRole.UserRole, result.output)
            self.set_status(row, self.tr("改名成功"))
        elif result.cancelled:
            self.cancelled += 1
            self.set_status(row, self.tr("已取消"))
        else:
            self.failed += 1
            self.set_status(row, result.error or self.tr("改名失败"))
        self.progress.setValue(self.succeeded + self.failed + self.cancelled)

    def start_task(self) -> None:
        self.refresh_controls()
        self.task.finished.connect(self.finish_task)
        self.task.start()

    def cancel_conversion(self) -> None:
        if self.task is not None:
            self.task.cancel()
            self.cancel.setEnabled(False)
            self.summary.setText(self.tr("正在停止…"))

    def finish_task(self) -> None:
        task, self.task = self.task, None
        if isinstance(task, BatchTask):
            skipped = len(self.rows) - len(self.ready)
            self.rows = {
                row.data(0, Qt.ItemDataRole.UserRole) or path: row
                for path, row in self.rows.items()
            }
            self.ready.clear()
            self.summary.setText(
                self.tr("成功 {} 个 · 失败 {} 个 · 取消 {} 个 · 跳过 {} 个").format(
                    self.succeeded, self.failed, self.cancelled, skipped
                )
            )
        task.deleteLater()
        self.refresh_controls()
        if self.closing:
            self.window().close()

    def refresh_controls(self) -> None:
        active = self.task is not None
        self.drop.setEnabled(not active)
        self.rules.setEnabled(not active)
        self.remove.setEnabled(not active and bool(self.files.selectedItems()))
        self.clear.setEnabled(not active and bool(self.rows))
        self.preview.setEnabled(not active and bool(self.rows))
        self.apply.setEnabled(not active and bool(self.ready))
        self.cancel.setEnabled(active and not self.task.cancellation.is_set())
        self.cancel.setVisible(active)
        self.progress.setVisible(active)

    @staticmethod
    def set_status(row: QTreeWidgetItem, message: str) -> None:
        row.setText(2, message)
        row.setToolTip(2, message)
