from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QWidget


class Preferences:
    OUTPUT_FOLDER = "files/defaultOutputFolder"
    DARK_MODE = "appearance/darkMode"

    def __init__(self, store: QSettings | None = None) -> None:
        self.store = store if store is not None else QSettings("FreeBox", "FreeBox")

    def dark_mode(self) -> bool:
        return self.store.value(self.DARK_MODE, False, bool)

    def set_dark_mode(self, enabled: bool) -> None:
        self.store.setValue(self.DARK_MODE, enabled)
        self.store.sync()

    def configured_folder(self) -> Path | None:
        value = self.store.value(self.OUTPUT_FOLDER, "", str)
        path = Path(value)
        return path if path.is_absolute() else None

    def output_folder(self) -> Path | None:
        folder = self.configured_folder()
        return folder if folder is not None and folder.is_dir() else None

    def set_output_folder(self, folder: Path | None) -> bool:
        if folder is None:
            self.store.remove(self.OUTPUT_FOLDER)
        else:
            self.store.setValue(self.OUTPUT_FOLDER, str(folder))
        self.store.sync()
        return self.store.status() == QSettings.Status.NoError


def preferred_output(page: QWidget, fallback: Path | None = None) -> Path | None:
    preferences = getattr(page.window(), "preferences", None)
    if preferences is not None:
        return preferences.output_folder() or fallback
    return fallback
