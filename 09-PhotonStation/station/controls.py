"""Small, scale-independent controls shared by the station pages."""

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QComboBox, QFrame, QLabel, QSizePolicy, QWidget

from .theme import BORDER, MUTED, PRIMARY
from .widgets import box, btn, label

# Stroke coordinates in a 24-unit view box. Qt draws these at the target DPI.
GLYPHS = {
    "station": [
        [(2, 4), (22, 4), (22, 17), (2, 17), (2, 4)],
        [(8, 21), (16, 21)],
        [(12, 17), (12, 21)],
        [(5, 11), (8, 11), (10, 7), (14, 14), (16, 10), (19, 10)],
    ],
    "plan": [
        [(3, 6), (21, 6)],
        [(3, 12), (21, 12)],
        [(3, 18), (21, 18)],
        [(8, 4), (8, 8)],
        [(16, 10), (16, 14)],
        [(10, 16), (10, 20)],
    ],
    "doe": [
        [(8, 3), (16, 3)],
        [(10, 3), (10, 9), (4, 19), (5, 21), (19, 21), (20, 19), (14, 9), (14, 3)],
        [(8, 13), (16, 13)],
    ],
    "spc": [[(3, 3), (3, 21), (22, 21)], [(7, 15), (11, 9), (15, 13), (21, 5)]],
    "history": [[(2, 5), (2, 10), (7, 10)], [(12, 7), (12, 12), (16, 14)]],
    "start": [[(6, 3), (20, 12), (6, 21), (6, 3)]],
    "stop": [[(5, 5), (19, 5), (19, 19), (5, 19), (5, 5)]],
    "export": [
        [(12, 3), (12, 15)],
        [(7, 10), (12, 15), (17, 10)],
        [(3, 15), (3, 21), (21, 21), (21, 15)],
    ],
    "side": [[(2, 4), (22, 4), (22, 20), (2, 20), (2, 4)], [(9, 4), (9, 20)]],
    "logo": [[(2, 12), (6, 12), (10, 4), (14, 20), (18, 12), (22, 12)]],
    "folder": [
        [(2, 5), (10, 5), (12, 8), (22, 8), (22, 19), (2, 19), (2, 5)],
        [(2, 11), (22, 11)],
    ],
}


def icon(key, color=MUTED):
    pix = QPixmap(72, 72)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(3, 3)
    painter.setPen(
        QPen(
            QColor(color),
            2.25 if key == "logo" else 1.75,
            Qt.SolidLine,
            Qt.RoundCap,
            Qt.RoundJoin,
        )
    )
    if key == "history":
        painter.drawArc(QRectF(3, 3, 18, 18), -174 * 16, 340 * 16)
    for path in GLYPHS[key]:
        painter.drawPolyline(QPolygonF([QPointF(*p) for p in path]))
    painter.end()
    return QIcon(pix)


def decorate(button, key, color=MUTED, side=16):
    button.setIcon(icon(key, color))
    button.setIconSize(QSize(side, side))
    return button


class Combo(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(MUTED), 1.3, Qt.SolidLine, Qt.RoundCap))
        x = self.width() - 15
        y = self.height() / 2
        p.drawPolyline(
            QPolygonF([QPointF(x - 4, y - 2), QPointF(x, y + 2), QPointF(x + 4, y - 2)])
        )


class ShortLabel(QLabel):
    """Elide long status strings while retaining the full text in tooltips."""

    def __init__(self):
        super().__init__()
        self.full = ""
        self.setObjectName("sub")
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def setText(self, text):
        self.full = text
        self.setToolTip(text)
        self.refresh()

    def refresh(self):
        super().setText(
            self.fontMetrics().elidedText(
                self.full, Qt.ElideRight, max(1, self.width() - 2)
            )
        )

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.refresh()


class Position(QWidget):
    def __init__(self):
        super().__init__()
        self.pos = None
        self.setFixedHeight(75)
        self.setAccessibleName("三轴位置，单位微米")

    def set(self, values):
        self.pos = values
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        start, end = 25, self.width() - 69
        for j, k in enumerate("XYZ"):
            y = j * 25 + 12
            p.setPen(QColor(MUTED))
            p.drawText(0, y - 10, 20, 20, Qt.AlignVCenter, k)
            p.setPen(QPen(QColor(BORDER), 1.3))
            p.drawLine(start, y, end, y)
            mid = (start + end) // 2
            for x in (start, mid, end):
                p.drawLine(x, y - 3, x, y + 3)
            val = self.pos[j] if self.pos else None
            if val is not None:
                x = mid + (end - start) * val / (2 * (12, 12, 60)[j])
                p.setPen(QPen(QColor(PRIMARY), 2))
                p.drawLine(QPointF(mid, y), QPointF(x, y))
                p.setBrush(QColor(PRIMARY))
                p.drawEllipse(QPointF(x, y), 3, 3)
            p.setPen(QColor(PRIMARY))
            p.drawText(
                end + 2,
                y - 11,
                66,
                22,
                Qt.AlignRight | Qt.AlignVCenter,
                "—" if val is None else f"{val:+.3f}",
            )


def rule():
    f = QFrame()
    f.setObjectName("rule")
    f.setFixedHeight(1)
    return f


def switch(items, fn):
    f, l = box(True, "", 0, 2)
    buttons = []
    for i, s in enumerate(items):
        b = btn(s, lambda i=i: fn(i), "tab")
        b.setCheckable(True)
        b.setAutoExclusive(True)
        l.addWidget(b)
        buttons.append(b)
    buttons[0].setChecked(True)
    return f, buttons


def readout(name, unit):
    f, l = box(style="", pad=0, gap=1)
    l.addWidget(label(name, "metric"))
    r, h = box(True, "", 0, 5)
    v = label("—", "big")
    h.addWidget(v)
    u = label(unit, "sub")
    h.addWidget(u, 0, Qt.AlignBottom)
    u.setContentsMargins(0, 0, 0, 5)
    h.addStretch()
    l.addWidget(r)
    return f, v
