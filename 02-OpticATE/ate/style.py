"""LZYUI palette, vector controls and linked measurement plots."""

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QWidget

WHITE = "#FFFFFF"
SIDE = "#F6F7F9"
INK = "#111827"
MUTED = "#6B7280"
BLUE = "#3A6A9B"
HOVER = "#2C537A"
DOWN = "#203F61"
SEL = "#EEF3F8"
BORDER = "#E2E5EA"
GRID = "#ECEEF2"
OFF = "#F3F4F6"
GRAY = "#9CA3AF"
RED = "#B91C1C"
TEAL = "#166534"
TRACE = "#177CA0"
REF = "#DF8139"
SKY = "#5597B9"
POINT = "#E76727"
COLORS = {
    "PASS": TEAL,
    "FAIL": RED,
    "RUNNING": BLUE,
    "ERROR": RED,
    "INCOMPLETE": "#92400E",
    "READY": MUTED,
    "异常": RED,
    "中断": "#92400E",
    "测量中": BLUE,
}

STYLE = """
QWidget {font:13px "Microsoft YaHei UI";color:@INK;}
QWidget#base,QStackedWidget,QDialog,QTabWidget::pane,QScrollArea {background:@WHITE;border:0;}
QFrame#nav{background:@WHITE;border-bottom:1px solid @BORDER;}
QFrame#side{background:@SIDE;border-right:1px solid @GRID;}
QFrame#foot{background:@WHITE;border-top:1px solid @BORDER;}
QFrame#rule{background:@GRID;border:none;}
QLabel{background:transparent;border:0;}
QLabel#big{font-size:17px;font-weight:600;color:@INK;}
QLabel#brand{font:600 17px "Microsoft YaHei UI","Segoe UI";color:@INK;}
QLabel#section{font-size:15px;font-weight:600;color:@INK;}
QLabel#mini,QLabel#unit{font-size:12px;color:@MUTED;}
QLabel#unit{font:12.5px "Consolas","Segoe UI";padding-bottom:4px;}
QLabel#cap{font-size:13px;color:#4B5563;}
QLabel#value{font:600 30px "Segoe UI","Microsoft YaHei UI";color:@INK;}
QLabel#current{font:600 13px "Consolas","Segoe UI";color:@BLUE;}
QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox{background:@WHITE;border:1px solid @BORDER;border-radius:8px;padding:5px 10px;min-height:22px;selection-background-color:@BLUE;selection-color:@WHITE;font-family:"Consolas","Microsoft YaHei UI";}
QComboBox{padding-right:24px;font-family:"Microsoft YaHei UI";}
QComboBox::drop-down{width:22px;border:0;}
QComboBox::down-arrow{image:url(__ARROW__);width:11px;height:7px;}
QComboBox QAbstractItemView{background:@WHITE;border:1px solid @BORDER;selection-background-color:@SEL;selection-color:@HOVER;outline:0;}
QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus{border:1px solid @BLUE;}
QPushButton{background:@WHITE;border:1px solid @BORDER;border-radius:8px;padding:6px 12px;min-height:22px;}
QPushButton:hover{background:#F1F3F6;color:@INK;border-color:#CBD2D9;}
QPushButton:pressed{background:#E5E7EB;}
QPushButton:focus{border:1px solid @BLUE;}
QPushButton#primary{background:@BLUE;color:@WHITE;border:1px solid @BLUE;font-weight:600;font-size:13.5px;}
QPushButton#primary:hover{background:@HOVER;border-color:@HOVER;}
QPushButton#primary:pressed{background:@DOWN;border-color:@DOWN;}
QPushButton#stop{color:@RED;border-color:#F5C6CB;background:@WHITE;}
QPushButton#stop:hover{background:#FDECEC;}
QPushButton:disabled,QPushButton#primary:disabled,QPushButton#stop:disabled{background:@OFF;color:@GRAY;border-color:@OFF;}
QPushButton#tool,QPushButton#navbtn,QPushButton#text{background:transparent;color:#4B5563;border:1px solid transparent;padding:5px 10px;border-radius:8px;}
QPushButton#navbtn{border-color:@BORDER;padding:5px 12px;color:@INK;}
QPushButton#text{color:@MUTED;padding:4px 10px;border-radius:6px;}
QPushButton#tool:hover,QPushButton#navbtn:hover,QPushButton#text:hover{color:@INK;background:#F1F3F6;border-color:transparent;}
QPushButton#text:checked{color:@INK;background:#EEF0F4;font-weight:600;}
QPushButton#tool:disabled,QPushButton#text:disabled{color:@GRAY;background:transparent;}
QTableWidget{background:@WHITE;border:0;outline:none;selection-background-color:@SEL;selection-color:@DOWN;gridline-color:@GRID;}
QTableWidget::item{border-bottom:1px solid @GRID;padding:4px 6px;}
QHeaderView::section{background:@SIDE;color:@MUTED;font-size:12px;border:0;border-bottom:1px solid @GRID;padding:8px 4px;}
QTabBar::tab{background:transparent;padding:8px 14px;color:@MUTED;border:0;border-radius:6px;margin-right:4px;}
QTabBar::tab:selected{background:#EEF0F4;color:@INK;font-weight:600;}
QPlainTextEdit{background:@WHITE;color:@INK;border:1px solid @BORDER;border-radius:8px;padding:8px;font:12.5px "Consolas","Microsoft YaHei UI";}
QProgressBar{background:@GRID;border:0;border-radius:2px;}
QProgressBar::chunk{background:@BLUE;border-radius:2px;}
QSlider::groove:horizontal{height:3px;background:@BORDER;border-radius:2px;}
QSlider::sub-page:horizontal{background:@BLUE;border-radius:2px;}
QSlider::handle:horizontal{background:@BLUE;width:11px;margin:-4px 0;border-radius:5px;}
QSlider::handle:horizontal:disabled,QSlider::sub-page:horizontal:disabled{background:@BORDER;}
QScrollBar:vertical{width:8px;background:@SIDE;}
QScrollBar::handle:vertical{background:#CBD2D9;min-height:24px;border-radius:4px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}
QToolTip{background:@WHITE;color:@INK;padding:6px 8px;border:1px solid @BORDER;}
"""
for _name, _val in list(globals().items()):
    if isinstance(_val, str) and _val.startswith("#"):
        STYLE = STYLE.replace("@" + _name, _val)


def icon(name, color=MUTED):
    """20 px line icons, rendered at 3× for fractional display scaling."""
    pix = QPixmap(60, 60)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.scale(3, 3)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(color), 1.55, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))

    def path(*points):
        a = QPainterPath(QPointF(*points[0]))
        for pt in points[1:]:
            a.lineTo(QPointF(*pt))
        p.drawPath(a)

    if name == "settings":
        for y, x in [(4, 7), (10, 13), (16, 6)]:
            path((2, y), (x - 2, y))
            path((x + 2, y), (18, y))
            p.drawEllipse(QPointF(x, y), 2, 2)
    elif name in ("open", "export"):
        path((2, 12), (2, 17), (18, 17), (18, 12))
        a, b = (2, 12) if name == "export" else (12, 2)
        path((10, a), (10, b))
        path((6, (a + b) / 2), (10, a), (14, (a + b) / 2))
    elif name == "history":
        p.drawArc(QRectF(2.5, 2.5, 15, 15), 166 * 16, -305 * 16)
        path((2, 3), (2, 8), (7, 8))
        path((10, 6), (10, 10), (13, 12))
    elif name == "back":
        path((9, 4), (3, 10), (9, 16))
        path((3, 10), (17, 10))
    elif name == "play":
        path((5, 3), (16, 10), (5, 17), (5, 3))
    elif name == "pause":
        path((7, 4), (7, 16))
        path((13, 4), (13, 16))
    elif name == "repeat":
        path((13, 2), (17, 6), (13, 10))
        path((17, 6), (3, 6), (3, 10))
        path((7, 10), (3, 14), (7, 18))
        path((3, 14), (17, 14), (17, 10))
    elif name == "next":
        path((3, 10), (17, 10))
        path((11, 4), (17, 10), (11, 16))
    p.end()
    pix.setDevicePixelRatio(3)
    return QIcon(pix)


class Chart(QWidget):
    picked = Signal(int)

    def __init__(self, power=False):
        super().__init__()
        self.power = power
        self.setMinimumSize(252, 106 if power else 154)
        self.reset(1e-9)

    def reset(self, target):
        self.target = target
        self.points = []
        self.cursor = -1
        self.interactive = False
        self.unsetCursor()
        self.update()

    def add(self, row):
        self.points.append(row)
        self.cursor = len(self.points) - 1
        self.update()

    def mousePressEvent(self, event):
        if self.interactive and self.points and hasattr(self, "span"):
            x, w, end = self.span
            v = (event.position().x() - x) * end / w
            self.picked.emit(
                min(range(len(self.points)), key=lambda i: abs(self.points[i][0] - v))
            )

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton:
            self.mousePressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        f = QFont("Segoe UI")
        f.setPixelSize(12)
        p.setFont(f)
        x, y = 48, 13
        w, h = self.width() - x - 21, self.height() - y - 38
        pts = self.points
        end = (
            max(5, math.ceil(pts[-1][0] / 5) * 5)
            if pts and self.interactive
            else max(15, math.ceil(pts[-1][0] / 5) * 5)
            if pts
            else 15
        )
        self.span = (x, w, end)
        low, high = -15, 0
        if self.power:
            low, high = -20, 0
            if pts:
                low = math.floor((pts[-1][1] - 0.3) / 5) * 5
                high = math.ceil((pts[0][1] + 0.3) / 5) * 5
                low = min(low, high - 5)

        def px(a):
            return x + w * a / end

        def py(v):
            return y + h * (high - v) / (high - low)

        def stroke(x1, y1, x2, y2, c=GRID, thick=1, dash=False):
            p.setPen(QPen(QColor(c), thick, Qt.DashLine if dash else Qt.SolidLine))
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        def write(rect, s, align=Qt.AlignCenter, c=MUTED):
            p.setPen(QColor(c))
            p.drawText(QRectF(*rect), align, s)

        if self.power:
            step = 5 if (high - low) / 5 <= max(2, h / 22) else 10
            ticks = list(range(high, low - 1, -step))
            if high - low == 5:
                ticks = [high, high - 2.5, low]
        else:
            ticks = range(-15, 1, 3)
        for val in ticks:
            yy = py(val)
            stroke(x, yy, x + w, yy)
            write(
                (0, yy - 10, x - 9, 20),
                f"{val:g}" if self.power else ("1" if not val else f"1e{val}"),
                Qt.AlignRight | Qt.AlignVCenter,
            )
        n = 10 if self.power and w > 560 else 5
        for i in range(n + 1):
            a = i * end / n
            xx = px(a)
            stroke(xx, y, xx, y + h)
            write((xx - 21, y + h + 3, 42, 17), f"{a:g}")
        write((x, y + h + 18, w, 20), "VOA 衰减量 / dB")
        if not self.power:
            yy = py(math.log10(self.target))
            stroke(x, yy, x + w, yy, REF, 1.6, True)
        if not pts:
            write(
                (x, y + h * 0.21, w, 24),
                "等待接收功率采样" if self.power else "第 6 项开始时绘制曲线",
            )
            p.end()
            return
        positions = [
            QPointF(px(a), py(rx if self.power else math.log10(max(1e-15, b))))
            for a, rx, b, g in pts
        ]
        c = SKY if self.power else TRACE
        curve = QPainterPath(positions[0])
        for pt in positions[1:]:
            curve.lineTo(pt)
        p.setPen(QPen(QColor(c), 2.0))
        p.drawPath(curve)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c))
        for pt in positions[:: max(1, math.ceil(len(positions) * 7 / w))]:
            p.drawEllipse(pt, 2.5, 2.5)
        pt = positions[self.cursor]
        if self.cursor < len(pts) - 1 or self.power:
            stroke(pt.x(), y, pt.x(), y + h, REF, 1, True)
        p.setPen(QPen(QColor(WHITE), 1.5))
        p.setBrush(QColor(POINT))
        p.drawEllipse(pt, 5, 5)
        p.end()
