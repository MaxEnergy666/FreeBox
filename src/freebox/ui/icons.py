from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

STROKES = {
    "upload": (
        ((12, 15), (12, 3)),
        ((7, 8), (12, 3), (17, 8)),
        ((4, 15), (4, 20), (20, 20), (20, 15)),
    ),
    "cube": (
        ((3, 7), (12, 2), (21, 7), (21, 17), (12, 22), (3, 17), (3, 7), (12, 12), (21, 7)),
        ((12, 12), (12, 22)),
    ),
    "grid": tuple(
        ((x, y), (x + 6, y), (x + 6, y + 6), (x, y + 6), (x, y)) for x in (3, 14) for y in (3, 14)
    ),
    "folder": (((3, 6), (9, 6), (11, 9), (21, 9), (21, 19), (3, 19), (3, 6)),),
    "text": (((4, 5), (20, 5)), ((12, 5), (12, 19)), ((8, 19), (16, 19))),
    "settings": (
        ((3, 8), (8, 8)),
        ((14, 8), (21, 8)),
        ((3, 16), (12, 16)),
        ((18, 16), (21, 16)),
        ((10, 5), (10, 11)),
        ((15, 13), (15, 19)),
    ),
    "info": (((12, 5), (12, 5.7)), ((9, 10), (12, 10), (12, 19)), ((8, 19), (16, 19))),
    "document": (
        ((5, 3), (14, 3), (19, 8), (19, 21), (5, 21), (5, 3)),
        ((14, 3), (14, 8), (19, 8)),
        ((8, 12), (16, 12)),
        ((8, 16), (14, 16)),
    ),
    "merge": (
        ((4, 4), (16, 4), (16, 7)),
        ((4, 4), (4, 17), (7, 17)),
        ((8, 8), (20, 8), (20, 21), (8, 21), (8, 8)),
        ((11, 13), (17, 13)),
        ((11, 17), (17, 17)),
    ),
    "split": (
        ((3, 5), (9, 5), (9, 19), (3, 19), (3, 5)),
        ((15, 5), (21, 5), (21, 19), (15, 19), (15, 5)),
        ((12, 7), (12, 10)),
        ((12, 14), (12, 17)),
    ),
    "compress": (
        ((8, 4), (8, 8), (4, 8)),
        ((16, 4), (16, 8), (20, 8)),
        ((4, 16), (8, 16), (8, 20)),
        ((20, 16), (16, 16), (16, 20)),
        ((10, 12), (14, 12)),
    ),
    "image": (
        ((3, 5), (21, 5), (21, 19), (3, 19), (3, 5)),
        ((3, 16), (8, 11), (12, 15), (16, 11), (21, 16)),
        ((16, 8), (16.1, 8)),
    ),
    "resize": (
        ((9, 4), (4, 4), (4, 9)),
        ((15, 20), (20, 20), (20, 15)),
        ((4, 4), (10, 10)),
        ((20, 20), (14, 14)),
        ((14, 4), (20, 4), (20, 10)),
        ((4, 14), (4, 20), (10, 20)),
    ),
    "portrait": (
        ((5, 4), (19, 4), (19, 20), (5, 20), (5, 4)),
        ((8, 16), (9, 14), (15, 14), (16, 16)),
        ((10, 10), (11, 8), (13, 8), (14, 10), (13, 12), (11, 12), (10, 10)),
    ),
    "scan": (
        ((8, 4), (4, 4), (4, 8)),
        ((16, 4), (20, 4), (20, 8)),
        ((4, 16), (4, 20), (8, 20)),
        ((20, 16), (20, 20), (16, 20)),
        ((8, 10), (16, 10)),
        ((8, 14), (14, 14)),
    ),
    "cutout": (
        ((3, 19), (3, 5), (16, 5)),
        ((3, 19), (16, 19)),
        ((3, 15), (8, 11), (12, 15), (16, 12)),
        ((20, 5), (20, 9)),
        ((18, 7), (22, 7)),
        ((20, 13), (20, 15)),
        ((20, 18), (20, 19)),
    ),
    "sheet": (
        ((4, 5), (20, 5), (20, 19), (4, 19), (4, 5)),
        ((4, 10), (20, 10)),
        ((4, 14), (20, 14)),
        ((10, 5), (10, 19)),
    ),
    "rename": (
        ((3, 8), (12, 8)),
        ((3, 12), (10, 12)),
        ((3, 16), (12, 16)),
        ((13, 16), (14, 12), (20, 6), (22, 8), (16, 14), (13, 16)),
    ),
    "qr": (
        ((3, 3), (9, 3), (9, 9), (3, 9), (3, 3)),
        ((15, 3), (21, 3), (21, 9), (15, 9), (15, 3)),
        ((3, 15), (9, 15), (9, 21), (3, 21), (3, 15)),
        ((14, 13), (14, 17), (18, 17)),
        ((21, 13), (21, 17)),
        ((17, 21), (21, 21)),
    ),
    "chevron": (((9, 6), (15, 12), (9, 18)),),
    "back": (((11, 5), (4, 12), (11, 19)), ((4, 12), (20, 12))),
    "sun": (
        ((12, 2), (12, 4)),
        ((12, 20), (12, 22)),
        ((2, 12), (4, 12)),
        ((20, 12), (22, 12)),
        ((5, 5), (6.5, 6.5)),
        ((17.5, 17.5), (19, 19)),
        ((5, 19), (6.5, 17.5)),
        ((17.5, 6.5), (19, 5)),
    ),
}


def line_icon(name: str, color: QColor | str, size: int) -> QIcon:
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.setDevicePixelRatio(2.0)
    pixmap.fill(Qt.GlobalColor.transparent)
    with QPainter(pixmap) as painter:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(size / 24, size / 24)
        pen = QPen(QColor(color))
        pen.setWidthF(1.65)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        if name == "search":
            painter.drawEllipse(QPointF(10.5, 10.5), 5.5, 5.5)
            painter.drawLine(QPointF(14.4, 14.4), QPointF(20, 20))
        elif name == "moon":
            crescent = QPainterPath(QPointF(10.5, 3))
            crescent.cubicTo(4, 4.5, 1, 12.5, 5.5, 17.5)
            crescent.cubicTo(9.4, 22.4, 17.4, 22.2, 20.5, 16.8)
            crescent.cubicTo(12.5, 17.6, 7.5, 10.8, 10.5, 3)
            crescent.closeSubpath()
            painter.drawPath(crescent)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(color))
            for x, y, radius in ((16.5, 9.5, 2.5), (21, 5.7, 1.6)):
                spark = QPainterPath(QPointF(x, y - radius))
                spark.quadTo(x + radius * 0.3, y - radius * 0.3, x + radius, y)
                spark.quadTo(x + radius * 0.3, y + radius * 0.3, x, y + radius)
                spark.quadTo(x - radius * 0.3, y + radius * 0.3, x - radius, y)
                spark.quadTo(x - radius * 0.3, y - radius * 0.3, x, y - radius)
                painter.drawPath(spark)
        else:
            if name == "sun":
                painter.drawEllipse(QPointF(12, 12), 4.5, 4.5)
            for stroke in STROKES.get(name, STROKES["document"]):
                painter.drawPolyline(QPolygonF([QPointF(x, y) for x, y in stroke]))
    return QIcon(pixmap)
