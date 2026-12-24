"""Shared LZYUI palette, vector toolbar glyphs and responsive text."""

from string import Template
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QLabel,
    QComboBox,
    QSizePolicy,
    QDoubleSpinBox,
    QStyle,
    QStyleOptionSpinBox,
)

COLORS = dict(
    paper="#FFFFFF",
    rail="#F4F5F7",
    ink="#2C313A",
    muted="#616A76",
    primary="#3A6A9B",
    hover="#2C537A",
    pressed="#203F61",
    select="#ECF1F6",
    border="#DCDDDE",
    grid="#E9E9EA",
    disabled="#E2E3E6",
    inactive="#787B82",
    error="#B03636",
    teal="#008681",
    blue="#3163c7",
    orange="#c66928",
    reference="#94a7ba",
)


def stylesheet(path):
    return Template(path.read_text(encoding="utf8")).substitute(COLORS)


def stroke(painter, points):
    painter.drawPolyline(QPolygonF([QPointF(*p) for p in points]))


def pen(color, width=1.65):
    return QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


def glyph(name, color="muted"):
    pix = QPixmap(72, 72)
    pix.fill(Qt.transparent)
    with QPainter(pix) as p:
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(3, 3)
        p.setPen(pen(COLORS[color]))

        def draw(*points):
            stroke(p, points)

        if name == "file":
            draw((14, 3), (5, 3), (5, 21), (19, 21), (19, 8), (14, 3), (14, 8), (19, 8))
            draw((9, 14), (15, 14))
            draw((12, 11), (12, 17))
        elif name == "folder":
            draw((3, 18), (3, 5), (10, 5), (12, 7), (20, 7), (20, 10))
            draw((3, 19), (6, 10), (22, 10), (19, 19), (3, 19))
        elif name == "settings":
            for y, x in [(5, 8), (12, 16), (19, 10)]:
                draw((3, y), (x - 2, y))
                draw((x + 2, y), (21, y))
                p.drawEllipse(QPointF(x, y), 2, 2)
        elif name == "export":
            draw((3, 15), (3, 20), (21, 20), (21, 15))
            draw((12, 3), (12, 15))
            draw((7, 10), (12, 15), (17, 10))
        elif name == "help":
            p.drawEllipse(QPointF(12, 12), 9, 9)
            draw((12, 11), (12, 16))
            p.drawPoint(QPointF(12, 7.7))
        elif name == "reset":
            p.drawArc(QRectF(4, 4, 16, 16), 145 * 16, -297 * 16)
            draw((4, 3), (4, 9), (10, 9))
        elif name == "panel":
            p.drawRoundedRect(QRectF(2, 4, 20, 16), 2, 2)
            draw((9, 5), (9, 19))
        elif name == "signal":
            p.setPen(pen(COLORS["primary"], 2.1))
            draw((1, 13), (5, 13), (8, 4), (12, 20), (16, 8), (19, 13), (23, 13))
    return QIcon(pix)


class GainSpinBox(QDoubleSpinBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        opts = QStyleOptionSpinBox()
        self.initStyleOption(opts)
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(pen(COLORS["primary"], 1.5))
            for control, direction in (
                (QStyle.SC_SpinBoxUp, -1),
                (QStyle.SC_SpinBoxDown, 1),
            ):
                area = self.style().subControlRect(
                    QStyle.CC_SpinBox, opts, control, self
                )
                x, y = area.center().x(), area.center().y()
                stroke(
                    painter,
                    [
                        (x - 3.5, y - 1.5 * direction),
                        (x, y + 1.5 * direction),
                        (x + 3.5, y - 1.5 * direction),
                    ],
                )


class Combo(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(
                pen(COLORS["muted"] if self.isEnabled() else COLORS["inactive"], 1.4)
            )
            x, y = self.width() - 17, self.height() / 2
            stroke(p, [(x - 4, y - 2), (x, y + 2), (x + 4, y - 2)])

    def wheelEvent(self, event):
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


class FitLabel(QLabel):
    """Keep the full status available even when the window is narrow."""

    def __init__(self, text="", name="muted"):
        super().__init__()
        self.setObjectName(name)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumHeight(21)
        self.setText(text)

    def setText(self, text):
        self.full = text
        self.setToolTip(text)
        self.fit()

    def fit(self):
        super().setText(
            self.fontMetrics().elidedText(self.full, Qt.ElideRight, self.width() - 2)
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()
