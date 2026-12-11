from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QCheckBox

from freebox.ui.icons import line_icon
from freebox.ui.theme import theme_color


def vertical_gradient(rect: QRectF, *colors: str) -> QLinearGradient:
    gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    for index, color in enumerate(colors):
        gradient.setColorAt(index / (len(colors) - 1), QColor(color))
    return gradient


class ThemeSwitch(QCheckBox):
    def __init__(self, dark: bool) -> None:
        super().__init__()
        self.setFixedSize(108, 34)
        self.setAccessibleName(self.tr("深色模式"))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setChecked(dark)
        self.position = float(dark)
        self.animation = QVariantAnimation(self)
        self.animation.setDuration(110)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.valueChanged.connect(self.move_thumb)
        self.toggled.connect(self.slide_to)
        self.update_tooltip(dark)

    def update_tooltip(self, dark: bool) -> None:
        self.setToolTip(self.tr("切换到浅色模式") if dark else self.tr("切换到深色模式"))

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    def slide_to(self, dark: bool) -> None:
        self.update_tooltip(dark)
        self.animation.stop()
        self.animation.setStartValue(self.position)
        self.animation.setEndValue(float(dark))
        self.animation.start()

    def move_thumb(self, position: float) -> None:
        self.position = position
        self.update()

    def paintEvent(self, event) -> None:
        dark = self.isChecked()
        rim = ("#14161d", "#505565") if dark else ("#e0e3e9", "#ffffff")
        groove = ("#131620", "#252935", "#2d3240") if dark else ("#717a8d", "#c9ced9", "#dce0e7")
        thumb_edge = ("#a2aab9", "#444c5e") if dark else ("#ffffff", "#b3bbc9")
        thumb_face = ("#858ea2", "#666e81") if dark else ("#fafbfc", "#dfe3eb")
        track = QRectF(29, 4, 68, 34)
        well = track.adjusted(2, 2, -2, -2)
        thumb = QRectF(33 + 34 * self.position, 8, 26, 26)
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            scale = 0.8
            painter.translate((self.width() - 126 * scale) / 2, (self.height() - 42 * scale) / 2)
            painter.scale(scale, scale)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(vertical_gradient(track, *rim))
            painter.drawRoundedRect(track, 17, 17)
            painter.setBrush(vertical_gradient(well, *groove))
            painter.drawRoundedRect(well, 15, 15)
            painter.save()
            clip = QPainterPath()
            clip.addRoundedRect(well, 15, 15)
            painter.setClipPath(clip)
            center = thumb.center() + QPointF(0, 2)
            shadow = QRadialGradient(center, 17)
            shadow.setColorAt(0.65, QColor(9, 14, 25, 185 if dark else 132))
            shadow.setColorAt(1, Qt.GlobalColor.transparent)
            painter.setBrush(shadow)
            painter.drawEllipse(center, 17, 17)
            painter.restore()
            painter.setBrush(vertical_gradient(thumb, *thumb_edge))
            painter.drawEllipse(thumb)
            face = thumb.adjusted(1.25, 1.25, -1.25, -1.25)
            painter.setBrush(vertical_gradient(face, *thumb_face))
            painter.drawEllipse(face)
            active = theme_color("secondary")
            inactive = theme_color("handle_hover")
            painter.drawPixmap(1, 10, line_icon("sun", inactive if dark else active, 22).pixmap(22))
            painter.drawPixmap(
                103, 10, line_icon("moon", active if dark else inactive, 22).pixmap(22)
            )
            if self.hasFocus():
                painter.resetTransform()
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(theme_color("focus"), 1.5))
                painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 8, 8)
