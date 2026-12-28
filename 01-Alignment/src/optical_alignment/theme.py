"""Shared instrument controls and plotting style."""

from pathlib import Path

from matplotlib import rcParams
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6 import QtCore as C
from PySide6 import QtGui as G
from PySide6 import QtWidgets as W
from PySide6.QtSvg import QSvgRenderer

BG = "#f4f5f7"
PANEL = "#ffffff"
GRID = "#e9e9ea"
TRACK = "#e5eaed"
INK = "#2c313a"
MUTED = "#616a76"
ACCENT = "#3a6a9b"
AMBER = "#ac651e"
RED = "#b03636"
# Keep measurement colors independent of the controls and window theme.
FIELD = "viridis"
POWER = "#177ca0"
PEAK = "#df8139"
TRACE = "#5597b9"
POSITION = "#e76727"
FIT_Z = "#1e9480"
rcParams.update(
    {
        "font.family": "Microsoft YaHei",
        "axes.unicode_minus": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": GRID,
        "axes.labelcolor": MUTED,
        "axes.facecolor": PANEL,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "text.color": INK,
        "font.size": 8.5,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "grid.color": GRID,
        "grid.linewidth": 0.7,
        "axes.axisbelow": True,
        "legend.frameon": False,
        "savefig.facecolor": PANEL,
    }
)
STYLE = """
QMainWindow,QDialog,QWidget#root,QFrame#panel {background:@paper}
QWidget {font:13px 'Microsoft YaHei UI';color:@ink}
QFrame#rail {background:@base;border-right:1px solid @grid}
QFrame#readings {background:@paper;border-bottom:1px solid @grid}
QFrame#bar {background:@paper;border-bottom:1px solid @grid}
QFrame#footer {background:@paper;border-top:1px solid @grid}
QLabel {background:transparent}
QLabel#title {font-size:19px;font-weight:600}
QLabel#section {font-size:16px;font-weight:600}
QLabel#muted,QCheckBox {color:@muted}
QLabel#small {color:@muted;font-size:12px}
QLabel#num {font:15px 'Segoe UI';color:@ink}
QLabel#success {color:@accent;font-weight:600}
QLabel#warning {color:@warn}
QLabel#failure {color:@red}
QFrame#rule {background:@grid}
QFrame#rail QFrame#rule {background:#d6d8db}
QToolTip {background:@paper;color:@ink;border:1px solid #ccd6d9;padding:5px}
QComboBox,QLineEdit,QDoubleSpinBox {background:@paper;border:1px solid #dcddde;
    border-radius:6px;padding:4px 8px;min-height:23px;selection-background-color:@accent;selection-color:white}
QLineEdit,QDoubleSpinBox {font:14px 'Segoe UI'}
QComboBox {padding-right:18px}
QComboBox::drop-down {width:24px;border:none}
QComboBox QAbstractItemView {background:@paper;border:1px solid #dcddde;
    selection-background-color:#ecf1f6;selection-color:@ink;outline:none}
QListView::item {min-height:32px;padding:0 6px}
QPushButton {background:transparent;border:1px solid transparent;border-radius:4px;
    min-height:24px;padding:4px 10px}
QPushButton#link {color:@ink}
QPushButton#tab {color:@muted;padding:1px 8px;font-size:12px}
QPushButton#tab:checked {border-bottom:2px solid @accent;font-weight:600;background:#ecf1f6;color:@accent}
QPushButton:hover,QPushButton#link:hover,QPushButton#tab:hover {background:#f0f3f7;color:@ink}
QPushButton#tab:disabled {color:#87959b;background:transparent}
QPushButton:pressed {background:#dee7f0}
QPushButton#go {border-radius:6px;background:@accent;color:white;font-size:14px;font-weight:600;min-height:32px}
QPushButton#go:hover {background:#2c537a}
QPushButton#go:pressed {background:#203f61}
QPushButton#stop {background:@paper;border-color:#e8c7c7;color:@red;min-height:32px}
QPushButton#stop:hover {background:#fbe9e9}
QPushButton:disabled,QPushButton#go:disabled,QPushButton#stop:disabled,
QLineEdit:disabled,QComboBox:disabled,QDoubleSpinBox:disabled {color:#738187;background:#e9edef;border-color:transparent}
QPushButton:focus,QLineEdit:focus,QComboBox:focus,QDoubleSpinBox:focus {border:1px solid @accent}
QCheckBox {spacing:8px;min-height:23px}
QCheckBox:checked {color:@ink}
QCheckBox::indicator {width:16px;height:16px}
QCheckBox::indicator:unchecked {background:white;border:1px solid #b7c2cf;border-radius:3px;width:14px;height:14px}
QCheckBox::indicator:checked {image:url("@check")}
QPushButton#stop:disabled {background:#e2e3e6;color:#787b82}
QProgressBar {border:0;background:@grid;max-height:3px}
QProgressBar::chunk {background:@accent}
QSlider {background:@paper}
QTableWidget {background:@paper;alternate-background-color:@paper;border:0;outline:0;
    selection-background-color:#ecf1f6;selection-color:@ink}
QTableWidget::item {padding:4px 10px;border-bottom:1px solid @grid}
QTableWidget::item:selected {background:#ecf1f6;color:@ink}
QHeaderView::section {background:@base;color:@muted;border:0;padding:8px}
QScrollBar:vertical {background:@base;width:8px}
QScrollBar::handle:vertical {background:#b7c2c7;min-height:22px;border-radius:4px}
"""
for token, color in {
    "check": Path(__file__).with_name("check.svg").resolve().as_posix(),
    "paper": PANEL,
    "base": BG,
    "grid": GRID,
    "ink": INK,
    "muted": MUTED,
    "accent": ACCENT,
    "warn": AMBER,
    "red": RED,
}.items():
    STYLE = STYLE.replace("@" + token, color)

# Simple outline controls, drawn at the display scale without an icon font.
PATHS = {
    "pulse": "M1 12H6L9 4L14 20L17 12H23",
    "play": "M6 4L19 12L6 20Z",
    "pause": "M8 5V19M16 5V19",
    "stop": "M5 5H19V19H5Z",
    "folder": "M3 6V4H10L13 7H21V19H3V6Z M3 10H21",
    "report": "M4 3V20H21M9 15V11M14 15V5M19 15V8",
    "trial": "M9 3H15M10 3V10L4 19Q3 21 6 21H18Q21 21 20 19L14 10V3M8 14H16",
    "history": "M3 5V10H8 M3 10A9 9 0 1 1 5 18 M12 7V12L15 14",
    "down": "M6 9L12 15L18 9",
    "target": "M2 12H7M17 12H22M12 2V7M12 17V22M12 4A8 8 0 1 1 11.99 4",
}


def icon(name, color=MUTED):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[name]}" stroke="{color}" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.9" fill="none"/></svg>'
    pix = G.QPixmap(72, 72)
    pix.fill(C.Qt.transparent)
    painter = G.QPainter(pix)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    return G.QIcon(pix)


class Combo(W.QComboBox):
    def __init__(self):
        super().__init__()
        self.setSizeAdjustPolicy(W.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setView(W.QListView())
        self.setMaxVisibleItems(11)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = G.QPainter(self)
        painter.fillRect(
            self.width() - 24,
            3,
            20,
            self.height() - 6,
            G.QColor(PANEL if self.isEnabled() else "#e9edef"),
        )
        icon("down").paint(
            painter, self.width() - 22, (self.height() - 15) // 2, 15, 15
        )
        painter.end()


def button(text, callback, kind="link", symbol=None):
    b = W.QPushButton(text, objectName=kind)
    if symbol:
        b.setIcon(
            icon(
                symbol,
                PANEL if kind == "go" else ACCENT if symbol == "play" else MUTED,
            )
        )
        b.setIconSize(C.QSize(17, 17))
    b.clicked.connect(callback)
    b.setCursor(C.Qt.PointingHandCursor)
    b.setAutoDefault(False)
    return b


def label(text="", kind="muted"):
    return W.QLabel(text, objectName=kind)


def layout(parent=None, horizontal=False, margin=0, gap=0):
    box = (W.QHBoxLayout if horizontal else W.QVBoxLayout)(parent)
    box.setContentsMargins(*((margin,) * 4 if isinstance(margin, int) else margin))
    box.setSpacing(gap)
    return box


def panel(parent, weight=0, horizontal=False, margin=0, gap=0, name="panel"):
    frame = W.QFrame(objectName=name)
    parent.addWidget(frame, weight)
    return layout(frame, horizontal, margin, gap)


def rule(parent, vertical=False):
    line = W.QFrame(objectName="rule")
    (line.setFixedWidth if vertical else line.setFixedHeight)(1)
    parent.addWidget(line)


def chart(parent):
    fig = Figure(figsize=(4, 2), dpi=100, facecolor=PANEL)
    canvas = FigureCanvasQTAgg(fig)
    canvas.setStyleSheet(f"background:{PANEL}")
    canvas.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Ignored)
    parent.addWidget(canvas, 1)
    return fig, canvas


def number(low, high, step, value):
    spin = W.QDoubleSpinBox()
    spin.setDecimals(3)
    spin.setRange(low, high)
    spin.setSingleStep(step)
    spin.setValue(value)
    spin.setButtonSymbols(W.QAbstractSpinBox.NoButtons)
    spin.setToolTip("直接输入数值，或按上下方向键调整")
    return spin


class Ruler(W.QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(46, 20)
        self.value = None

    def paintEvent(self, event):
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        y = self.height() // 2
        w = self.width() - 10
        p.setPen(G.QPen(G.QColor("#c9d4d8"), 1))
        p.drawLine(5, y, w + 5, y)
        for x in [5, w // 2 + 5, w + 5]:
            p.drawLine(x, y - 4, x, y + 4)
        if self.value is not None:
            x = 5 + round((1 + self.value) * w / 2)
            p.setPen(G.QPen(G.QColor(ACCENT), 2))
            p.drawLine(w // 2 + 5, y, x, y)
            p.setBrush(G.QColor(ACCENT))
            p.drawEllipse(C.QPoint(x, y), 3, 3)
        p.end()


class Timeline(W.QSlider):
    """Keep native keyboard support with absolute pointer seeking."""

    def paintEvent(self, event):
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        p.fillRect(self.rect(), G.QColor(PANEL))
        y = self.height() // 2
        x = 7 + round(
            (self.width() - 14)
            * (self.value() - self.minimum())
            / max(1, self.maximum() - self.minimum())
        )
        for a, b, c in [(7, self.width() - 7, TRACK), (7, x, ACCENT)]:
            p.setPen(G.QPen(G.QColor(c), 2, C.Qt.SolidLine, C.Qt.RoundCap))
            p.drawLine(a, y, b, y)
        p.setPen(C.Qt.NoPen)
        p.setBrush(G.QColor(INK if self.hasFocus() else ACCENT))
        p.drawEllipse(C.QPoint(x, y), 5, 5)
        p.end()

    def mousePressEvent(self, event):
        if event.button() == C.Qt.LeftButton:
            self.sliderPressed.emit()
            self.mouseMoveEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & C.Qt.LeftButton:
            ratio = (event.position().x() - 7) / max(self.width() - 14, 1)
            self.setValue(
                round(self.minimum() + ratio * (self.maximum() - self.minimum()))
            )

    def mouseReleaseEvent(self, event):
        self.sliderReleased.emit()
