from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QPushButton

from freebox.core.tool_registry import ToolInfo
from freebox.ui.icons import line_icon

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


def icon_badge(glyph: str, size: int) -> QLabel:
    badge = label("", "ToolBadge")
    icon_size = round(size * 0.59)
    badge.setPixmap(line_icon(glyph, "#474750", icon_size).pixmap(icon_size))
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
