from pathlib import Path

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QTreeWidget, QTreeWidgetItem

from freebox.core.tool_registry import ToolInfo
from freebox.ui.icons import line_icon
from freebox.ui.theme import theme_color

ASSETS = Path(__file__).parent / "assets"

TOOL_ICONS = {
    "word-to-pdf": "document",
    "pdf-merge": "merge",
    "pdf-pages": "split",
    "pdf-compress": "compress",
    "image-convert": "image",
    "image-resize": "resize",
    "image-compress": "compress",
    "id-photo": "portrait",
    "image-ocr": "scan",
    "image-background": "cutout",
    "qrcode-generate": "qr",
    "excel-to-csv": "sheet",
    "batch-rename": "rename",
}


def label(text: str, style: str) -> QLabel:
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(style)
    return widget


class IconLabel(QLabel):
    def __init__(self, name: str, glyph: str, size: int, color: str = "secondary") -> None:
        super().__init__(objectName=name)
        self.glyph = glyph
        self.glyph_size = size
        self.glyph_color = color
        self.refresh_icon()

    def refresh_icon(self) -> None:
        self.setPixmap(
            line_icon(self.glyph, theme_color(self.glyph_color), self.glyph_size).pixmap(
                self.glyph_size
            )
        )

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.Type.PaletteChange:
            self.refresh_icon()
        super().changeEvent(event)


def icon_badge(glyph: str, size: int) -> QLabel:
    badge = IconLabel("ToolBadge", glyph, round(size * 0.59))
    badge.setFixedSize(size, size)
    badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return badge


def tool_badge(tool: ToolInfo, size: int) -> QLabel:
    return icon_badge(TOOL_ICONS.get(tool.id, tool.icon), size)


def button(text: str, style: str = "Secondary") -> QPushButton:
    widget = QPushButton(text)
    widget.setObjectName(style)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    return widget


STATUS_COLOR = Qt.ItemDataRole.UserRole + 1


def set_status_color(row: QTreeWidgetItem, column: int, color: str) -> None:
    row.setData(column, STATUS_COLOR, color)
    row.setForeground(column, theme_color(color))


def refresh_status_colors(tree: QTreeWidget) -> None:
    for index in range(tree.topLevelItemCount()):
        row = tree.topLevelItem(index)
        for column in range(row.columnCount()):
            if color := row.data(column, STATUS_COLOR):
                row.setForeground(column, theme_color(color))


class DropArea(QFrame):
    files_dropped = Signal(list)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("DropArea")
        self.setAcceptDrops(True)
        self.setProperty("dragging", False)

    def _highlight(self, enabled: bool) -> None:
        self.setProperty("dragging", enabled)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event) -> None:
        if self.isEnabled() and event.mimeData().hasUrls():
            if any(url.isLocalFile() for url in event.mimeData().urls()):
                self._highlight(True)
                event.acceptProposedAction()

    def dragMoveEvent(self, event) -> None:
        event.acceptProposedAction()

    def dragLeaveEvent(self, event) -> None:
        self._highlight(False)
        event.accept()

    def dropEvent(self, event) -> None:
        self._highlight(False)
        if self.isEnabled():
            self.files_dropped.emit(
                [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
            )
            event.acceptProposedAction()
