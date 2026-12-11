import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPalette
from PySide6.QtWidgets import QApplication

from freebox import __version__
from freebox.ui.main_window import MainWindow
from freebox.ui.widgets import ASSETS


def create_app() -> QApplication:
    app = QApplication(sys.argv[:1])
    app.setApplicationName("FreeBox")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(QIcon(str(ASSETS / "freebox.png")))
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyle("Fusion")
    palette = app.palette()
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#34353c"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#fafafd"))
    palette.setColor(QPalette.ColorRole.Link, QColor("#474750"))
    palette.setColor(QPalette.ColorRole.LinkVisited, QColor("#595c64"))
    app.setPalette(palette)
    app.setFont(QFont("Microsoft YaHei UI", 10))
    theme = Path(__file__).parent / "ui" / "styles" / "freebox.qss"
    app.setStyleSheet(
        theme.read_text(encoding="utf-8").replace("@assets/", f"{ASSETS.as_posix()}/")
    )
    return app


def configure_logging() -> None:
    location = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    if not location:
        return
    directory = Path(location)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            directory / "freebox.log", maxBytes=256_000, backupCount=2, encoding="utf-8"
        )
    except OSError:
        return
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[handler],
    )


def main() -> int:
    app = create_app()
    configure_logging()
    window = MainWindow()
    window.show()
    return app.exec()
