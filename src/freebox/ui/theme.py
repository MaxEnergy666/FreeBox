from functools import lru_cache
from pathlib import Path
from string import Template

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QWidget

# Keep the stylesheet, native controls and custom-painted details in the same palette.
COLORS = {
    "window": ("#fcfcfd", "#1b1c20"),
    "rail": ("#f0f1f3", "#22242a"),
    "surface": ("#ffffff", "#24262c"),
    "subtle": ("#f5f5f7", "#202227"),
    "text": ("#25262b", "#eeeff3"),
    "secondary": ("#474750", "#ced0da"),
    "nav_text": ("#484951", "#c9cbd4"),
    "muted": ("#595c64", "#b3b6c2"),
    "placeholder": ("#686b73", "#a9adb9"),
    "border": ("#dcdee2", "#3a3d47"),
    "field_border": ("#c9cbd1", "#535762"),
    "divider": ("#ededf0", "#32353e"),
    "hover": ("#e6e7ea", "#30333c"),
    "selection": ("#eaeaec", "#343845"),
    "selected_text": ("#34353c", "#f3f4f7"),
    "accent": ("#34353c", "#c9cbd6"),
    "on_accent": ("#ffffff", "#202127"),
    "accent_hover": ("#494a52", "#dbdde5"),
    "accent_pressed": ("#24252a", "#b2b5c2"),
    "focus": ("#5b5c66", "#a2a8be"),
    "accent_focus": ("#b7bac5", "#555c71"),
    "handle": ("#adafb6", "#606573"),
    "handle_hover": ("#858790", "#989dab"),
    "success": ("#116d63", "#85cfbb"),
    "error": ("#a13935", "#f6a19c"),
}

PALETTE_ROLES = {
    QPalette.ColorRole.Window: "window",
    QPalette.ColorRole.WindowText: "text",
    QPalette.ColorRole.Base: "surface",
    QPalette.ColorRole.AlternateBase: "subtle",
    QPalette.ColorRole.Text: "text",
    QPalette.ColorRole.Button: "surface",
    QPalette.ColorRole.ButtonText: "secondary",
    QPalette.ColorRole.ToolTipBase: "surface",
    QPalette.ColorRole.ToolTipText: "text",
    QPalette.ColorRole.PlaceholderText: "placeholder",
    QPalette.ColorRole.Link: "secondary",
    QPalette.ColorRole.LinkVisited: "muted",
    QPalette.ColorRole.Highlight: "accent",
    QPalette.ColorRole.HighlightedText: "on_accent",
    QPalette.ColorRole.Light: "field_border",
    QPalette.ColorRole.Midlight: "hover",
    QPalette.ColorRole.Mid: "handle_hover",
    QPalette.ColorRole.Dark: "border",
    QPalette.ColorRole.Shadow: "window",
}


def theme_color(name: str) -> QColor:
    return QColor(COLORS[name][bool(QApplication.instance().property("freeboxDarkMode"))])


@lru_cache(maxsize=2)
def theme_stylesheet(dark: bool) -> str:
    source = Path(__file__).parent / "styles" / "freebox.qss"
    return Template(source.read_text(encoding="utf-8")).substitute(
        {name: values[dark] for name, values in COLORS.items()},
        assets=(Path(__file__).parent / "assets").as_posix(),
    )


def style_widget(widget: QWidget, dark: bool) -> bool:
    if widget.property("freeboxStyledDark") == dark:
        return False
    widget.setStyleSheet(theme_stylesheet(dark))
    widget.setProperty("freeboxStyledDark", dark)
    return True


def apply_theme(dark: bool) -> None:
    app = QApplication.instance()
    if app.property("freeboxDarkMode") == dark:
        return
    app.setProperty("freeboxDarkMode", dark)
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark if dark else Qt.ColorScheme.Light)
    colors = {name: values[dark] for name, values in COLORS.items()}
    palette = QPalette()
    for role, name in PALETTE_ROLES.items():
        palette.setColor(role, QColor(colors[name]))
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(colors["placeholder"]))
    app.setPalette(palette)
