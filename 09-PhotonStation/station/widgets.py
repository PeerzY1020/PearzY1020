import pyqtgraph as pg
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from .theme import BLUE, MUTED, RED, TEAL

pg.setConfigOptions(antialias=True, background="w", foreground=MUTED)


def label(s="", name=""):
    w = QLabel(s)
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(name)
    return w


def btn(title, slot, style=""):
    b = QPushButton(title)
    b.setObjectName(style)
    b.clicked.connect(lambda checked=False: slot())
    return b


def box(horizontal=False, style="card", pad=13, gap=8):
    f = QFrame()
    f.setObjectName(style)
    l = (QHBoxLayout if horizontal else QVBoxLayout)(f)
    l.setContentsMargins(pad, pad, pad, pad)
    l.setSpacing(gap)
    return f, l


def row(*widgets):
    f, l = box(True, "", 0)
    for w in widgets:
        if w is None:
            l.addStretch()
        else:
            l.addWidget(w)
    return f


def table(cols):
    t = QTableWidget(0, len(cols))
    t.setHorizontalHeaderLabels(cols)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    t.verticalHeader().hide()
    t.verticalHeader().setMinimumSectionSize(19)
    t.verticalHeader().setDefaultSectionSize(29)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setShowGrid(False)
    t.setAlternatingRowColors(False)
    t.setMinimumHeight(82)
    return t


def fill(t, rows):
    t.setRowCount(0)
    t.setRowCount(len(rows))
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            item = QTableWidgetItem(str(v))
            item.setTextAlignment(Qt.AlignCenter)
            item.setToolTip(str(v))
            if v in ("PASS", "FAIL", "ERROR"):
                item.setForeground(QColor(TEAL if v == "PASS" else RED))
            t.setItem(i, j, item)


class Chart(pg.PlotWidget):
    def sizeHint(self):
        return QSize(245, 130)


def graph(title, axis_x, axis_y, color=BLUE, pad=10):
    f, l = box(pad=pad, gap=6)
    desc = label("", "sub") if title else None
    if title:
        l.addWidget(row(label(title, "title"), None, desc))
    g = Chart()
    g.setMinimumSize(190, 120)
    g.showGrid(x=True, y=True, alpha=0.16)
    for side in ("left", "bottom"):
        g.getAxis(side).setStyle(maxTickLevel=1)
    g.getAxis("left").enableAutoSIPrefix(False)
    g.setLabel("left", axis_y)
    g.setLabel("bottom", axis_x)
    g.setMenuEnabled(False)
    g.hideButtons()
    l.addWidget(g, 1)
    curve = g.plot(pen=pg.mkPen(color, width=2.2))
    return f, g, curve, desc


def line(g, y, color):
    return g.addLine(y=y, pen=pg.mkPen(color, width=1.4, style=Qt.DashLine))
