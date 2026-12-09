from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from freebox.ui.preferences import Preferences
from freebox.ui.widgets import button, label


class SettingsPage(QWidget):
    def __init__(self, preferences: Preferences) -> None:
        super().__init__()
        self.preferences = preferences
        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 24, 34, 28)
        layout.setSpacing(14)
        layout.addWidget(label(self.tr("设置"), "PageTitle"))

        panel = QFrame(objectName="Panel")
        form = QVBoxLayout(panel)
        form.setContentsMargins(18, 14, 18, 14)
        form.addWidget(label(self.tr("默认保存位置"), "SectionTitle"))
        row = QHBoxLayout()
        self.location = QLineEdit()
        self.location.setReadOnly(True)
        self.location.setAccessibleName(self.tr("默认保存位置"))
        self.location.setPlaceholderText(self.tr("按各工具的默认位置保存"))
        row.addWidget(self.location, 1)
        self.choose_folder = button(self.tr("选择默认文件夹"))
        self.choose_folder.clicked.connect(self.choose_output)
        row.addWidget(self.choose_folder)
        form.addLayout(row)
        self.reset = button(self.tr("清除默认位置"), "Quiet")
        self.reset.clicked.connect(lambda: self.save(None))
        note = label(self.tr("选择后自动保存。每次导出时仍可更换位置。"), "Muted")
        note.setWordWrap(True)
        actions = QHBoxLayout()
        actions.addWidget(note, 1)
        actions.addWidget(self.reset)
        form.addLayout(actions)
        self.status = label("", "SectionTitle")
        self.status.setWordWrap(True)
        form.addWidget(self.status)
        layout.addWidget(panel)
        layout.addStretch()
        self.refresh_controls()

    def choose_output(self) -> None:
        initial = self.preferences.output_folder() or Path.home()
        chosen = QFileDialog.getExistingDirectory(self, self.tr("选择默认保存位置"), str(initial))
        if chosen:
            folder = Path(chosen)
            if not folder.is_dir():
                self.status.setText(self.tr("所选文件夹已不可用，请重新选择。"))
                return
            self.save(folder)

    def save(self, folder: Path | None) -> None:
        saved = self.preferences.set_output_folder(folder)
        self.refresh_controls()
        self.status.setText(self.tr("设置已保存。") if saved else self.tr("无法保存设置，请重试。"))

    def refresh_controls(self) -> None:
        folder = self.preferences.configured_folder()
        self.location.setText(str(folder) if folder else "")
        self.location.setToolTip(self.location.text())
        self.reset.setEnabled(folder is not None)
        if folder is not None and self.preferences.output_folder() is None:
            self.status.setText(self.tr("默认文件夹已不可用，暂按各工具的默认位置保存。"))
        else:
            self.status.clear()
