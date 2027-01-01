import re, sys, traceback
from pathlib import Path
from PySide6.QtCore import Qt, QAbstractTableModel, QThread, Signal, QTimer, QSize
from PySide6.QtGui import QColor, QFont, QPixmap, QIcon
from theme import COLORS, GainSpinBox, Combo, FitLabel, glyph, stylesheet
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QFrame,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QTableView,
    QAbstractItemView,
    QScrollArea,
    QBoxLayout,
    QFileDialog,
    QMessageBox,
    QDialog,
    QFormLayout,
    QDialogButtonBox,
    QHeaderView,
)
import pyqtgraph as pg
import numpy as np
import pandas as pd
from engine import Study, ingest, LIMITS, NM, GHZ
from metrics import match, linked, flag, summarize, channels, emit

BASE = (
    Path(sys.executable).parent
    if getattr(sys, "frozen", False)
    else Path(__file__).parent
)
ASSET = Path(__file__).parent
TEAL, BLUE, ORANGE = (COLORS[x] for x in ["teal", "blue", "orange"])
pg.setConfigOptions(
    antialias=True, background=COLORS["paper"], foreground=COLORS["muted"]
)
LABELS = dict(
    device="设备",
    phase="批次",
    target="设定 dB",
    n="记录数",
    mean="PD 均值",
    median="PD 中位数",
    abs_p95="PD |值| P95",
    channel_median="谱均值中位数",
    flat_n="多通道数",
    flat_median="平坦度中位数",
    flat_p95="平坦度 P95",
    channel_abs_p95="谱均 |值| P95",
    days_min="最短 / 天",
    days_max="最长 / 天",
    masks="加载组合数",
    id="编号",
    pin="输入 dBm",
    pout="输出 dBm",
    gain="总增益",
    error="PD 偏差",
    flat="平坦度",
    spectral_error="谱均偏差",
    drift="PD 变化",
    spectrum_delta="谱均变化",
    channels="通道数",
    reason="配对状态",
    flags="复查项",
    date="采集时间",
    source="来源 JSON",
    row="序号",
    power_bin="功率下限 dBm",
    load_bin="通道数",
    family="加载集",
    loading="加载方式",
    eligible="初测数",
    coverage="覆盖率 %",
    dpin="输入变化",
    partner="配对编号",
    days="间隔 / 天",
    repeat="重复序号",
    attenuation="衰减设置",
)
NAMES = {"booster": "功放", "preamp": "前放", "initial": "初测", "retest": "复测"}


def label(v, style=""):
    w = QLabel(v)
    w.setObjectName(style)
    return w


def box(parent, h=True, style="plain", padding=(12, 9, 12, 9), stretch=0):
    f = QFrame()
    f.setObjectName(style)
    lay = (QHBoxLayout if h else QVBoxLayout)(f)
    lay.setContentsMargins(*padding)
    lay.setSpacing(9)
    parent.addWidget(f, stretch)
    return lay


def button(lay, text, fn, style="", name=""):
    w = QPushButton(text)
    w.setObjectName(style or name)
    w.setAccessibleName(name or text)
    w.clicked.connect(lambda: fn())
    lay.addWidget(w)
    return w


def display(v):
    if pd.isna(v):
        return "—"
    if isinstance(v, (float, np.floating)):
        return f"{v:.3f}".rstrip("0").rstrip(".")
    return str(v).replace("booster / ", "功放  ").replace("preamp / ", "前放  ")


class Table(QAbstractTableModel):
    def __init__(self, d):
        super().__init__()
        self.d = d
        self.cols = d.columns.tolist()

    def rowCount(self, p=None):
        return len(self.d)

    def columnCount(self, p=None):
        return len(self.cols)

    def headerData(self, i, o, role):
        if role == Qt.DisplayRole and o == Qt.Horizontal:
            return LABELS.get(self.cols[i], self.cols[i])

    def data(self, i, role):
        if not i.isValid():
            return
        if role == Qt.TextAlignmentRole:
            return Qt.AlignCenter
        if role in (Qt.DisplayRole, Qt.ToolTipRole):
            return display(self.d.iat[i.row(), i.column()])
        if role == Qt.ForegroundRole and self.cols[i.column()] == "flags":
            return QColor(ORANGE)

    def sort(self, i, order):
        if 0 <= i < len(self.cols):
            self.layoutAboutToBeChanged.emit()
            self.d = self.d.sort_values(
                self.cols[i], ascending=order == Qt.AscendingOrder, kind="stable"
            )
            self.layoutChanged.emit()


class Loader(QThread):
    ok = Signal(object, object)
    fail = Signal(str)
    note = Signal(str)

    def __init__(self, p, tol):
        super().__init__()
        self.p = p
        self.tol = tol

    def run(self):
        try:
            s = (
                Study.load(self.p)
                if self.p.suffix.lower() == ".npz"
                else ingest(
                    self.p,
                    lambda n, f: self.note.emit(
                        f"正在读取第 {n} 个文件  ·  {Path(f).name}"
                    ),
                )
            )
            self.note.emit("正在检查两期加载组合和实测功率…")
            a = linked(s.df, match(s.df, self.tol))
            self.ok.emit(s, a)
        except Exception as e:
            self.fail.emit(str(e) + "\n" + traceback.format_exc()[-500:])


def chart(lay):
    v = box(lay, False, "plot", (0, 0, 0, 0), stretch=1)
    v.setSpacing(4)
    header = box(v, True, "plain", (0, 0, 0, 0))
    header.setSpacing(4)
    title = label("", "title")
    header.addWidget(title)
    header.addStretch()
    w = pg.PlotWidget()
    w.panel = v.parentWidget()
    w.legends = []
    for i in range(2):
        b = QPushButton()
        b.setObjectName("legend")
        b.setCheckable(True)
        b.toggled.connect(lambda on, i=i: toggle_series(w, i, on))
        w.legends.append(b)
        header.addWidget(b)
        b.hide()
    w.setMinimumSize(240, 140)
    w.setMenuEnabled(False)
    w.hideButtons()
    w.showGrid(y=True, alpha=0.17)
    w.setMouseEnabled(x=True, y=True)
    for axis in ("left", "bottom"):
        a = w.getAxis(axis)
        a.setPen(pg.mkPen(COLORS["border"]))
        a.setTextPen(pg.mkPen(COLORS["muted"]))
        font = QFont("Segoe UI")
        font.setPixelSize(12)
        a.setStyle(tickFont=font, tickLength=-4)
        a.enableAutoSIPrefix(False)
    w.getAxis("left").setWidth(46)
    w.getAxis("bottom").setHeight(27)
    v.addWidget(w, 1)
    w.caption = title
    w.sub = label("", "muted")
    w.sub.setAlignment(Qt.AlignCenter)
    v.addWidget(w.sub)
    w.empty = label("", "empty")
    w.empty.setAlignment(Qt.AlignCenter)
    v.addWidget(w.empty, 1)
    clear(w, "等待载入测量数据")
    return w


def toggle_series(w, i, on):
    if i < len(w.series):
        w.series[i].setVisible(on)
        w.legends[i].setIcon(series_icon([TEAL, BLUE][i] if on else COLORS["disabled"]))


def series_icon(color):
    pix = QPixmap(36, 12)
    pix.fill(QColor(color))
    return QIcon(pix)


def clear(w, text, keys=(), sub=""):
    w.clear()
    w.series = []
    w.setToolTip("")
    w.caption.setText(text if keys else "")
    w.setVisible(bool(keys))
    w.empty.setVisible(not keys)
    w.empty.setText("" if keys else text)
    w.sub.setText(sub)
    w.sub.setVisible(bool(sub))
    for i, b in enumerate(w.legends):
        b.setVisible(i < len(keys))
        if i < len(keys):
            b.setText(keys[i])
            b.setIcon(series_icon([TEAL, BLUE][i]))
            b.setIconSize(QSize(12, 8))
            b.setToolTip("点击隐藏或显示此数据系列")
            b.setChecked(True)
    w.getAxis("bottom").setTicks(None)
    w.enableAutoRange()


def line(w, x, y, c=TEAL, dots=False):
    x, y = np.array(x, float), np.array(y, float)
    if not np.isfinite(y).any():
        return
    w.series.append(
        w.plot(
            x,
            y,
            pen=pg.mkPen(c, width=2),
            symbol="o" if dots or np.isfinite(y).sum() == 1 else None,
            symbolBrush=c,
            symbolPen="w",
            symbolSize=6,
            connect="finite",
        )
    )


def zero(w, y=0):
    w.addItem(
        pg.InfiniteLine(
            pos=y, angle=0, pen=pg.mkPen(COLORS["reference"], style=Qt.DashLine)
        )
    )


class Window(QMainWindow):
    def __init__(self, source):
        super().__init__()
        self.setWindowTitle("EDFA  ·  光放大器性能分析系统")
        self.resize(1350, 875)
        self.setMinimumSize(820, 540)
        self.s = None
        self.page = 0
        self.limits = LIMITS
        self.tol = 0.20
        self.focus_data = None
        root = QWidget()
        root.setObjectName("body")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        top = box(outer, False, "top", (16, 0, 16, 0))
        top.setSpacing(0)
        tools = box(top, True, "plain", (0, 0, 0, 0))
        tools.setSpacing(3)
        tools.parentWidget().setFixedHeight(57)
        self.toggle = button(tools, "", self.toggle_panel, "toggle", "显示或隐藏筛选栏")
        self.toggle.setIcon(glyph("panel"))
        self.toggle.setToolTip("显示或隐藏筛选栏")
        self.toggle.setCheckable(True)
        self.brand = label("EDFA 光放大器性能分析", "brand")
        tools.addWidget(self.brand)
        tools.addSpacing(15)
        self.tabbar = box(tools, True, "plain", (0, 0, 0, 0))
        self.tabbar.setSpacing(2)
        self.tools = tools
        self.top = top
        self.nav = []
        for i, t in enumerate(["设备对比", "工况分析", "复测稳定性", "测量明细"]):
            b = button(self.tabbar, t, lambda i=i: self.switch(i), "nav")
            b.setCheckable(True)
            self.nav.append(b)
        self.nav[0].setChecked(True)
        self.tabbar.addStretch()
        tools.addStretch()
        for title, func, icon in [
            ("导入文件", lambda: self.open(False), "file"),
            ("导入目录", lambda: self.open(True), "folder"),
            ("分析设置", self.settings, "settings"),
            ("指标说明", self.help, "help"),
            ("导出表格", self.export, "export"),
        ]:
            main = icon == "export"
            b = button(tools, title, func, "go" if main else "tool")
            b.setIcon(glyph(icon, "paper" if main else "muted"))
            b.setIconSize(QSize(17, 17))
        self.export_btn = b
        self.export_btn.setEnabled(False)
        warning = box(outer, True, "alert", (18, 3, 18, 3))
        self.alert = warning.parentWidget()
        self.warning = FitLabel(name="warning")
        warning.addWidget(self.warning, 1)
        button(
            warning,
            "查看详情",
            lambda: QMessageBox.warning(self, "无法载入", self.failure),
            "tool",
        )
        button(warning, "关闭", self.alert.hide, "tool")
        self.alert.hide()

        split = box(outer, True, "plain", (0, 0, 0, 0), 1)
        split.setSpacing(0)

        def region(name):
            scroll = QScrollArea()
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.setObjectName(name)
            scroll.setWidgetResizable(True)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            pane = QFrame()
            pane.setObjectName(name)
            scroll.setWidget(pane)
            split.addWidget(scroll, int(name == "workspace"))
            return scroll, QVBoxLayout(pane)

        self.sidebar, filters = region("rail")
        filters.setContentsMargins(19, 18, 19, 18)
        filters.setSpacing(12)
        filters.addWidget(label("筛选条件", "title"))
        self.fields = {}

        def combo(items, name, title):
            row = box(filters, False, "plain", (0, 0, 0, 0))
            row.setSpacing(5)
            row.addWidget(label(title, "field"))
            w = Combo()
            w.setObjectName(name)
            w.setAccessibleName(title)
            w.setFocusPolicy(Qt.StrongFocus)
            w.addItems(items)
            row.addWidget(w)
            self.fields[w] = row.parentWidget()
            w.currentIndexChanged.connect(self.refresh)
            return w

        self.typ = combo(["全部类型", "功率放大器", "前置放大器"], "type", "放大器类型")
        self.site = combo(["全部设备"], "site", "设备站点")
        self.target = combo(["全部增益"], "target", "目标增益")
        self.phase = combo(["初测", "复测"], "phase", "测量批次")
        self.family = combo(
            ["全部加载集", "fix", "extraLow", "random", "extraRandom", "custom"],
            "family",
            "加载集",
        )
        self.load = combo(
            [
                "全部通道数",
                "单通道",
                "双通道",
                "3–10 路",
                "11–30 路",
                "31–60 路",
                "61–94 路",
                "满载 95 路",
            ],
            "load",
            "开通通道数",
        )
        self.group = combo(["按输入功率", "按通道数", "按加载集"], "group", "工况分组")
        self.flag = combo(
            [
                "全部记录",
                "有复查项",
                "PD 读数可疑",
                "总增益偏差",
                "平坦度超限",
                "复测变化超限",
                "匹配成功",
                "未匹配",
            ],
            "flag",
            "记录筛查",
        )
        self.fields[self.flag].hide()
        self.fields[self.group].hide()
        self.pairing = label("", "muted")
        self.pairing.setWordWrap(True)
        self.pairing.hide()
        filters.addWidget(self.pairing)
        self.reset_btn = button(filters, "重置", self.reset)
        self.reset_btn.setIcon(glyph("reset"))
        self.reset_btn.setToolTip("恢复默认条件并返回设备对比")
        filters.addStretch()
        sep = QFrame()
        sep.setObjectName("divider")
        sep.setFixedHeight(1)
        filters.addWidget(sep)
        self.threshold = label("", "muted")
        self.threshold.setWordWrap(True)
        filters.addWidget(self.threshold)

        self.work, body = region("workspace")
        self.body = body
        body.setContentsMargins(22, 0, 22, 0)
        body.setSpacing(17)
        readings = box(body, True, "readings", (0, 16, 0, 15))
        readings.setSpacing(8)
        self.kpis = []
        for i in range(4):
            v = box(readings, False, "plain", (0, 0, 0, 0), 1)
            v.setSpacing(2)
            a = label(
                ["测量记录", "总增益偏差中位数", "平坦度 P95", "待复查记录"][i], "key"
            )
            v.addWidget(a)
            linebox = box(v, True, "plain", (0, 0, 0, 0))
            linebox.setSpacing(5)
            b = label("—", "value")
            unit = label("", "unit")
            linebox.addWidget(b)
            linebox.addWidget(unit, 0, Qt.AlignBottom)
            unit.setContentsMargins(0, 0, 0, 5)
            linebox.addStretch()
            self.kpis.append((a, b, unit))
        self.graphs = box(body, True, "plain", (0, 0, 0, 0), 11)
        self.graphs.setSpacing(26)
        self.left = chart(self.graphs)
        self.right = chart(self.graphs)
        bottom = box(body, False, "data", (0, 10, 0, 6), 10)
        bottom.setSpacing(9)
        row = box(bottom, True, "plain", (0, 0, 0, 0))
        self.heading = label("测量数据", "title")
        row.addWidget(self.heading)
        row.addStretch()
        self.hint = label("", "muted")
        row.addWidget(self.hint)
        self.spectra_btn = button(row, "导出通道", lambda: self.export(True))
        self.spectra_btn.setIcon(glyph("export"))
        self.spectra_btn.setEnabled(False)
        self.table = QTableView()
        self.table.setMinimumHeight(138)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.viewport().installEventFilter(self)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(32)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.doubleClicked.connect(self.drill)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        bottom.addWidget(self.table, 1)
        footer = box(outer, True, "footer", (18, 5, 18, 5))
        self.source = label("COSMOS", "source")
        footer.addWidget(self.source)
        footer.addSpacing(14)
        self.note = FitLabel()
        footer.addWidget(self.note, 1)
        self.tip = label("", "muted")
        footer.addWidget(self.tip)
        self.compact = None
        self.arrange()
        if source.exists():
            self.start(source)
        else:
            self.note.setText("请选择 COSMOS 单机 JSON、仓库 ZIP 或数据目录。")

    def toggle_panel(self):
        self.sidebar.setVisible(self.toggle.isChecked())
        self.arrange()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "compact"):
            self.arrange()

    def arrange(self):
        width = self.width()
        compact = width < 1180
        if self.compact != compact:
            self.compact = compact
            self.toggle.setText("筛选" if compact else "")
            self.sidebar.setVisible(not compact)
            self.toggle.setChecked(not compact)
            tab = self.tabbar.parentWidget()
            if compact:
                self.top.addWidget(tab)
            else:
                self.tools.insertWidget(3, tab)
            for b in self.nav:
                b.setFixedHeight(39 if compact else 57)
        self.brand.setText("EDFA" if width < 900 else "EDFA 光放大器性能分析")
        rail = max(214, min(280, round(width * 0.207)))
        self.sidebar.setFixedWidth(rail)
        usable = width - (0 if self.sidebar.isHidden() else rail)
        stacked = usable < 895
        self.graphs.setDirection(
            QBoxLayout.TopToBottom if stacked else QBoxLayout.LeftToRight
        )
        self.graphs.setSpacing(14 if stacked else 24)
        empty = hasattr(self, "frame") and self.frame.empty
        self.graphs.parentWidget().setMinimumHeight(
            100 if empty else 434 if stacked else 220
        )
        self.graphs.parentWidget().setMaximumHeight(158 if empty else 16777215)
        self.right.panel.setVisible(not empty)
        self.body.setContentsMargins(14 if stacked else 22, 0, 14 if stacked else 22, 0)
        self.body.setSpacing(11 if self.height() < 720 else 17)
        self.tip.setVisible(width >= 1110)
        self.hint.setVisible(usable >= 680)
        self.threshold.setVisible(
            self.height() >= (775 if self.page in (1, 3) else 715) or self.page == 2
        )

    def help(self):
        QMessageBox.information(
            self,
            "指标与范围",
            "PD 总增益 = 总输出功率 − 总输入功率。偏差 = 实测增益 − 目标值。\n"
            "OCM 按已开通道逐一做输出减输入。谱均为已开通道的算术平均。平坦度为该谱峰谷差，单通道留空。\n"
            "复测变化 = 复测 − 初测。仅配对同设备、18 dB、相同模式、倾斜、加载集、开通组合、衰减和重复序号的唯一记录。输入容差可调。\n"
            "P95 为 95% 分位数。设备和工况页排除总增益为负或输出为 −50 dBm 的记录。统计按记录加权。\n"
            "功率分组从下限起每 2 dBm 一档，右端不含。复查阈值仅供筛选。\n"
            "点击表头排序，点选行查看通道。图表可以滚轮缩放，切换行自动重置。\n"
            "来源  functions-lab/COSMOS-EDFA-Dataset  ·  公开测量数据二次分析",
        )

    def start(self, p):
        self.alert.hide()
        self.setEnabled(False)
        self.note.setText("正在解析 " + p.name)
        self.worker = Loader(p, self.tol)
        self.worker.note.connect(self.note.setText)
        self.worker.ok.connect(self.ready)
        self.worker.fail.connect(self.failed)
        self.worker.start()

    def closeEvent(self, e):
        if hasattr(self, "worker") and self.worker.isRunning():
            e.ignore()
        else:
            super().closeEvent(e)

    def failed(self, msg):
        self.setEnabled(True)
        self.failure = msg
        self.warning.setText(
            "加载失败，已保留原有数据"
            if self.s is not None
            else "加载失败，请检查文件格式或重新导入"
        )
        self.note.setText("请查看错误详情或重新导入。")
        self.alert.show()

    def ready(self, s, d):
        self.setEnabled(True)
        self.alert.hide()
        self.s = s
        self.d = d
        self.d["flags"] = flag(d, self.limits)
        for w, values in [
            (self.site, sorted(d.device.str.split(" / ").str[-1].unique())),
            (self.target, [f"{v:g} dB" for v in sorted(d.target.unique())]),
        ]:
            w.blockSignals(True)
            while w.count() > 1:
                w.removeItem(1)
            w.addItems(values)
            w.blockSignals(False)
        self.source.setText(
            f"COSMOS   /   {len(s.audit)} 份文件   ·   {len(d):,} 条测量"
        )
        self.reset()
        if s.audit.issues.astype("string").fillna("").ne("").any():
            QMessageBox.warning(
                self, "导入检查", "部分文件或记录未导入。可在导入检查窗口保存清单。"
            )
            dest = QFileDialog.getSaveFileName(
                self, "导入检查", "audit.csv", "CSV (*.csv)"
            )[0]
            if dest:
                emit(s.audit, dest)

    def reset(self):
        if self.s is None:
            return
        for w in [
            self.typ,
            self.site,
            self.target,
            self.family,
            self.load,
            self.phase,
            self.group,
            self.flag,
        ]:
            w.blockSignals(True)
            w.setCurrentIndex(0)
            w.blockSignals(False)
        t = self.target.findText("18 dB")
        self.target.blockSignals(True)
        self.target.setCurrentIndex(max(t, 0))
        self.target.blockSignals(False)
        if not (self.d.phase == "initial").any():
            self.phase.blockSignals(True)
            self.phase.setCurrentIndex(1)
            self.phase.blockSignals(False)
        self.switch(0)

    def switch(self, i):
        self.page = i
        for j, b in enumerate(self.nav):
            b.setChecked(j == i)
        for field, visible in [
            (self.group, i == 1),
            (self.flag, i == 3),
            (self.target, i != 2),
            (self.phase, i != 2),
        ]:
            self.fields[field].setVisible(visible)
        self.pairing.setVisible(i == 2)
        self.arrange()
        self.refresh()

    def open(self, folder):
        p = (
            QFileDialog.getExistingDirectory(self, "选择单机测量目录")
            if folder
            else QFileDialog.getOpenFileName(
                self, "导入 COSMOS 数据", "", "测量数据 (*.json *.zip *.npz)"
            )[0]
        )
        if p:
            self.start(Path(p))

    def settings(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("分析设置  /  dB")
        form = QFormLayout(dlg)
        form.setContentsMargins(22, 20, 22, 18)
        form.setSpacing(13)
        dlg.setMinimumWidth(345)
        spins = []
        for title, val in zip(
            [
                "总增益绝对偏差 >",
                "多通道平坦度 >",
                "总增益绝对变化 >",
                "配对输入功率差 ≤",
            ],
            [*self.limits, self.tol],
        ):
            w = GainSpinBox()
            w.setRange(0, 100)
            w.setSuffix(" dB")
            w.setSingleStep(0.05)
            w.setValue(val)
            form.addRow(title, w)
            spins.append(w)
        form.addRow(label("项目复查阈值，仅用于筛查。", "muted"))
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("应用")
        buttons.button(QDialogButtonBox.Ok).setObjectName("go")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        form.addRow(buttons)
        if dlg.exec():
            self.limits = tuple(x.value() for x in spins[:3])
            self.tol = spins[-1].value()
            if self.s is not None:
                self.d = linked(self.s.df, match(self.s.df, self.tol))
                self.d["flags"] = flag(self.d, self.limits)
                self.refresh()

    def export(self, spectrum=False):
        if self.s is None:
            return
        d = self.focus_data if spectrum else self.export_data
        if d is None or d.empty:
            return QMessageBox.information(self, "导出", "当前没有可导出的数据。")
        name = (
            "channels"
            if spectrum
            else ["devices", "conditions", "retest", "measurements"][self.page]
        )
        path = QFileDialog.getSaveFileName(
            self, "导出当前筛选结果", name + ".csv", "CSV (*.csv)"
        )[0]
        if path:
            try:
                if not spectrum:
                    d = self.model.d if self.page != 3 else d.loc[self.model.d.index]
                if self.page != 3:
                    d = d.assign(
                        module_filter=self.typ.currentText(),
                        site_filter=self.site.currentText(),
                        gain_filter="18 dB"
                        if self.page == 2
                        else self.target.currentText(),
                        family_filter=self.family.currentText(),
                        channel_filter=self.load.currentText(),
                        phase_filter="复测减初测"
                        if self.page == 2
                        else self.phase.currentText(),
                    )
                emit(d.assign(tolerance_db=self.tol), path)
                self.note.setText(f"已导出 {len(d):,} 行  ·  {path}")
            except OSError as e:
                QMessageBox.warning(self, "导出失败", str(e))

    def refresh(self, *args):
        if self.s is None:
            return
        page = self.page
        d = self.d
        a = d.phase.eq(
            "initial" if page == 2 or not self.phase.currentIndex() else "retest"
        )
        if self.typ.currentIndex():
            a &= d.module.eq(["", "booster", "preamp"][self.typ.currentIndex()])
        if self.site.currentIndex():
            a &= d.device.str.endswith(" / " + self.site.currentText())
        if page == 2:
            a &= d.target.eq(18)
        elif self.target.currentIndex():
            a &= d.target.eq(float(self.target.currentText().split()[0]))
        if self.family.currentIndex():
            a &= d.family.eq(self.family.currentText())
        if self.load.currentIndex():
            a &= d.load_bin.eq(
                ["", "01", "02", "03–10", "11–30", "31–60", "61–94", "95"][
                    self.load.currentIndex()
                ]
            )
        if page == 3:
            k = self.flag.currentIndex()
            if k == 1:
                a &= d["flags"].ne("")
            elif 2 <= k <= 5:
                a &= d["flags"].str.contains(
                    ["", "", "PD 读数", "总增益", "平坦度", "复测变化"][k]
                )
            elif k == 6:
                a &= d.partner.notna()
            elif k == 7:
                a &= d.partner.isna() & d.target.eq(18)
        base = d[a]
        frame = base if page == 3 else base[~base.suspect]
        if page == 2:
            frame = frame[frame.partner.notna()]
        self.frame = frame
        self.arrange()
        self.focus_data = None

        def db(v):
            return "—" if pd.isna(v) else f"{v:+.3f}" if v < 0 else f"{v:.3f}"

        good = frame[~frame.suspect]
        cards = [
            ("测量记录", f"{len(frame):,}", "条"),
            ("总增益偏差中位数", db(good.error.median()), "dB"),
            ("平坦度 P95", db(good.flat.quantile(0.95)), "dB"),
            ("待复查记录", f"{base['flags'].ne('').sum():,}", "条"),
        ]
        self.threshold.setText(
            "复查阈值  /  dB<br><br><table width='100%'>"
            + "".join(
                f"<tr><td>{k}</td><td align='right'>&gt; {v:.2f}</td></tr>"
                for k, v in zip(
                    ("总增益绝对偏差", "多通道平坦度", "总增益绝对变化"), self.limits
                )
            )
            + "</table>"
        )
        self.pairing.setText(
            f"18 dB 初测与复测配对\n输入功率差绝对值 ≤ {self.tol:.2f} dB"
        )
        self.tip.setText("PD 总功率   ·   OCM 通道功率")
        self.work.verticalScrollBar().setValue(0)
        self.note.setText(
            f"汇总已排除 {base.suspect.sum():,} 条可疑读数，原始记录可在测量明细中查看。"
        )
        if page == 2:
            valid_base = base[~base.suspect]
            cards = [
                ("18 dB 配对数 / 初测数", f"{len(frame):,}", f"/ {len(valid_base):,}"),
                (
                    "配对覆盖率",
                    f"{100 * len(frame) / len(valid_base):.1f}" if len(valid_base) else "—",
                    "%",
                ),
                ("总增益 |变化| P95", db(frame.abs_drift.quantile(0.95)), "dB"),
                ("谱均 |变化| P95", db(frame.abs_spectral_delta.quantile(0.95)), "dB"),
            ]
            self.tip.setText(f"|输入功率差| ≤ {self.tol:.2f} dB")
            self.note.setText(
                "复测减初测。光路、仪表和系统配置均可能影响差异，不能据此判定老化。"
            )
        for (w, v, u), (k, n, unit) in zip(self.kpis, cards):
            w.setText(k)
            v.setText(n)
            u.setText(unit if n != "—" else "")

        self.heading.setText(
            [
                "设备统计   /   相对目标增益（dB）",
                "工况统计   /   相对目标增益（dB）",
                "配对统计   /   复测变化（dB）",
                "原始测量   /   增益与偏差（dB）",
            ][page]
        )
        self.hint.setText(
            "点选行查看通道   ·   点击表头排序"
            if page != 1 or self.group.currentIndex()
            else "输入功率每 2 dBm 一档，左闭右开"
        )
        if page in (0, 2):
            self.hint.setText("点选查看通道   ·   双击查看明细")
        clear(self.left, "没有符合条件的测量记录，请调整筛选条件。")
        clear(self.right, "请调整筛选条件")
        if page == 3:
            cols = "id device target channels pin pout gain error spectral_error flat flags drift spectrum_delta reason dpin partner days date family loading attenuation repeat source row".split()
            grid = frame[cols]
            self.export_data = frame
        else:
            key = (
                "device"
                if page != 1
                else ["power_bin", "load_bin", "family"][self.group.currentIndex()]
            )
            self.key = key
            grid = summarize(frame, [key], page == 2)
            if page == 2:
                valid_base = base[~base.suspect]
                grid = (
                    valid_base.groupby("device")
                    .size()
                    .rename("eligible")
                    .reset_index()
                    .merge(grid, how="left", on="device")
                )
                grid["n"] = grid.n.fillna(0).astype(int)
                grid.insert(3, "coverage", (100 * grid.n / grid.eligible).round(2))
            if len(grid) and len(frame):
                self.bars(grid, key, page == 2)
            elif page == 2:
                clear(self.left, "无 18 dB 复测配对，请调整筛选条件。")
            self.export_data = grid
        self.export_btn.setEnabled(bool(len(grid)))
        if page == 3 and frame.empty:
            self.note.setText("没有满足当前筛选条件的测量记录。")
        self.table.setSortingEnabled(False)
        self.model = Table(grid)
        self.table.setModel(self.model)
        head = self.table.horizontalHeader()
        head.setSortIndicator(-1, Qt.AscendingOrder)
        self.table.setSortingEnabled(True)
        head.setSectionResizeMode(QHeaderView.Interactive)
        head.setMinimumSectionSize(58)
        self.fit_columns()

        self.table.selectionModel().currentRowChanged.connect(self.select)
        self.model.layoutChanged.connect(self.sorted)
        self.table.scrollToTop()
        if len(grid):
            row = (
                grid.n.idxmax()
                if page in (1, 2)
                else (int(np.argmax(frame.channels.values)) if page == 3 else 0)
            )
            self.table.selectRow(int(row))
        self.spectra_btn.setEnabled(self.focus_data is not None)

    def eventFilter(self, obj, event):
        if (
            hasattr(self, "table")
            and obj is self.table.viewport()
            and event.type() == event.Type.Resize
        ):
            self.fit_columns()
        return super().eventFilter(obj, event)

    def fit_columns(self):
        if not hasattr(self, "model"):
            return
        widths = dict(
            device=116,
            flags=168,
            date=178,
            source=650,
            loading=340,
            reason=185,
            power_bin=112,
            family=106,
            id=76,
            n=72,
            target=76,
            eligible=72,
        )
        head = self.table.horizontalHeader()
        sizes = [
            max(
                widths.get(k, 68),
                head.fontMetrics().horizontalAdvance(LABELS.get(k, k)) + 20,
            )
            for k in self.model.cols
        ]
        extra = max(
            0, (self.table.viewport().width() - sum(sizes) - 1) // max(len(sizes), 1)
        )
        for i, x in enumerate(sizes):
            self.table.setColumnWidth(i, x + extra)

    def drill(self, index):
        if self.page not in (0, 2) or not index.isValid():
            return
        device = self.model.d.iloc[index.row()].device
        typ, site = device.split(" / ")
        for w in [self.typ, self.site, self.phase, self.target, self.flag]:
            w.blockSignals(True)
        self.site.setCurrentText(site)
        self.typ.setCurrentIndex(1 if typ == "booster" else 2)
        self.flag.setCurrentIndex(0)
        if self.page == 2:
            self.target.setCurrentText("18 dB")
            self.phase.setCurrentIndex(0)
            self.flag.setCurrentIndex(6 if self.model.d.iloc[index.row()].n else 7)
        for w in [self.typ, self.site, self.phase, self.target, self.flag]:
            w.blockSignals(False)
        self.switch(3)

    def sorted(self):
        row = self.table.currentIndex().row()
        if row >= 0:
            self.select(self.table.currentIndex())

    def bars(self, g, key, drift):
        w = self.left
        unit = "变化" if drift else "偏差"
        xlabel = {
            "device": "设备编号",
            "power_bin": "输入功率下限 / dBm",
            "load_bin": "开通通道数",
            "family": "加载集",
        }[key]
        clear(w, f"增益{unit}中位数 / dB", ("PD 总增益", "OCM 谱均"), xlabel)
        ticks = []
        for i, v in enumerate(g[key]):
            if key == "device":
                typ, site = v.split(" / ", 1) if " / " in str(v) else ("", str(v))
                m = re.match(r"^R(\d+)-(CO|LG)\d+$", site)
                if m:
                    v = ("B" if typ == "booster" else "P") + m.group(1) + ("L" if m.group(2) == "LG" else "C")
                else:
                    prefix = "B-" if typ == "booster" else ("P-" if typ == "preamp" else "")
                    v = (prefix + site)[:10]
            ticks.append((i, str(v)))
        if key == "device":
            w.setToolTip("B 功放，P 前放。数字为设备号，C 代表 CO1，L 代表 LG1。")
            w.sub.setText("设备编号     ·     B 功放     P 前放")
        else:
            w.setToolTip("")
        w.getAxis("bottom").setTicks([ticks])
        zero(w)
        for col, dx, c in [("median", -0.19, TEAL), ("channel_median", 0.19, BLUE)]:
            y = g[col].to_numpy(float)
            m = np.isfinite(y)
            x = np.arange(len(g))[m] + dx
            if len(x):
                bar = pg.BarGraphItem(x=x, height=y[m], width=0.35, brush=c, pen=None)
                w.series.append(bar)
                w.addItem(bar)
        w.setXRange(-0.55, len(g) - 0.45, padding=0.01)

    def select(self, i, *args):
        if not i.isValid() or i.row() >= len(self.model.d):
            return
        r = self.model.d.iloc[i.row()]
        w = self.right
        if self.page != 3:
            v = r[self.key]
            b = self.frame[self.frame[self.key] == v]
            if b.empty:
                clear(w, "该设备没有满足配对条件的记录。")
                self.focus_data = None
                self.spectra_btn.setEnabled(False)
                return
            c = channels(self.s, b if self.page == 2 else b.drop(columns="partner"))
            self.focus_data = c.assign(**{self.key: v})
            title = display(v)
            if self.key == "power_bin":
                title = f"[{v}, {v + 2}) dBm"
            if self.key == "load_bin":
                title += " 路"
            what = "变化" if self.page == 2 else "偏差"
            clear(
                w,
                f"通道{what} / dB",
                ("均值", "绝对值 P95"),
                f"波长 / nm     ·     {title}",
            )
            zero(w)
            line(w, c.nm, c["mean"], TEAL, True)
            line(w, c.nm, c.abs_p95, BLUE)
            w.setToolTip(
                "横轴为波长（nm）。仅统计开启的通道。导出通道可查看有效样本数。"
            )
        else:
            idx = int(r.id)
            g = self.s.gain(idx)
            s = self.s.spec[idx]
            clear(
                self.left,
                "功率谱 / dBm",
                ("输入", "输出"),
                f"波长 / nm     ·     记录 #{idx}",
            )
            line(self.left, NM, s[:, 0], TEAL, True)
            line(self.left, NM, s[:, 1], BLUE, True)
            keys = ("当前", "另一期") if pd.notna(r.partner) else ("当前",)
            clear(
                w,
                "增益谱 / dB",
                keys,
                f"波长 / nm     ·     虚线为目标增益 {r.target:g} dB",
            )
            zero(w, r.target)
            line(w, NM, g, TEAL, True)
            self.focus_data = pd.DataFrame(
                dict(
                    id=idx,
                    channel=np.arange(1, 96),
                    GHz=GHZ,
                    nm=NM,
                    pin=s[:, 0],
                    pout=s[:, 1],
                    gain=g,
                    target=r.target,
                )
            )
            if pd.notna(r.partner):
                alt = self.s.gain(int(r.partner))
                line(w, NM, alt, BLUE, True)
                self.focus_data["partner_id"] = int(r.partner)
                self.focus_data["partner_gain"] = alt
            self.focus_data = self.focus_data.dropna(subset=["gain"])
            self.note.setText(f"{r.source}    ·    第 {r.row} 条    ·    {r.reason}")

            w.setToolTip("横轴为波长（nm）。仅显示开启的通道。")
        self.spectra_btn.setEnabled(True)


def prepare(app):
    app.setStyle("Fusion")
    if app.platformName() == "offscreen":
        from PySide6.QtGui import QFontDatabase
        import os

        for fn in ["msyh.ttc", "msyhbd.ttc", "segoeui.ttf", "segoeuib.ttf"]:
            QFontDatabase.addApplicationFont(
                str(Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts" / fn)
            )
    app.setStyleSheet(stylesheet(ASSET / "style.qss"))
    app.setWindowIcon(glyph("signal"))


def launch():
    app = QApplication(sys.argv)
    prepare(app)
    verify = len(sys.argv) > 1 and sys.argv[1] == "--verify"
    window = Window(
        Path(sys.argv[1]) if len(sys.argv) > 1 and not verify else BASE / "study.npz"
    )
    screen = window.screen().availableGeometry()
    if app.platformName() == "offscreen":
        window.resize(1350, 875)
    else:
        window.resize(min(1350, screen.width() - 30), min(875, screen.height() - 55))
    window.show()
    if verify:

        def check():
            if window.s is None:
                QTimer.singleShot(250, check)
                return
            try:
                assert len(window.d) == 252640 and len(window.model.d) == 16
                window.switch(2)
                assert window.model.d.n.sum() == 18351
                window.typ.setCurrentIndex(2)
                window.site.setCurrentText("R5-CO1")
                app.processEvents()
                app.processEvents()
                window.grab().save(str(Path.cwd() / "verified.png"))
                window.reset()
                window.switch(3)
                assert len(window.focus_data) == 95
                app.exit(0)
            except Exception:
                Path("verify_error.txt").write_text(
                    traceback.format_exc(), encoding="utf8"
                )
                app.exit(1)

        QTimer.singleShot(250, check)
        QTimer.singleShot(30000, lambda: app.exit(2))
    return app.exec()


if __name__ == "__main__":
    sys.exit(launch())
