import copy
import json
import threading
from datetime import date
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThread, QTime, QTimer, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .bench import ADDRESSES, NAMES
from .engine import STATUS, run
from .plan import ITEMS, SCENARIOS, load_plan, validate
from .replay import HistoryScan, Replay
from .store import Store, export
from .style import (
    BLUE,
    COLORS,
    INK,
    MUTED,
    RED,
    REF,
    STYLE,
    TEAL,
    TRACE,
    WHITE,
    Chart,
    icon,
)


def label(s="", role=""):
    w = QLabel(s)
    w.setObjectName(role)
    w.setTextFormat(Qt.PlainText)
    return w


def button(s, fn, role=""):
    w = QPushButton(s)
    w.setObjectName(role)
    w.clicked.connect(fn)
    w.setCursor(Qt.PointingHandCursor)
    return w


def box(owner=None, vertical=False, pad=0, gap=10):
    lay = (QVBoxLayout if vertical else QHBoxLayout)(owner)
    lay.setContentsMargins(pad, pad, pad, pad)
    lay.setSpacing(gap)
    return lay


def panel(vertical=True, pad=16, gap=10, name="panel"):
    frame = QFrame()
    frame.setObjectName(name)
    return frame, box(frame, vertical, pad, gap)


def insert(lay, *items):
    for w in items:
        if w is None:
            lay.addStretch()
        elif isinstance(w, (QVBoxLayout, QHBoxLayout)):
            lay.addLayout(w)
        else:
            lay.addWidget(w)
    return lay


def line(*items):
    return insert(box(), *items)


def col(*items):
    return insert(box(vertical=True, gap=5), *items)


def table(cols):
    t = QTableWidget(0, len(cols))
    t.setHorizontalHeaderLabels(cols)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(35)
    t.horizontalHeader().setMinimumSectionSize(37)
    t.setShowGrid(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setFocusPolicy(Qt.NoFocus)
    return t


def fmt(x):
    return (
        "—"
        if x is None
        else str(x)
        if not isinstance(x, float)
        else f"{x:.4f}".rstrip("0").rstrip(".")
    )


def populate(t, i, values, accent=-1):
    if i >= t.rowCount():
        t.setRowCount(i + 1)
    for j, v in enumerate(values):
        s = fmt(v)
        cell = QTableWidgetItem(s)
        cell.setTextAlignment(Qt.AlignCenter)
        cell.setToolTip(s)

        if s in COLORS or j == accent:
            cell.setForeground(QColor(COLORS.get(s, BLUE)))
            font = QFont("Segoe UI")
            font.setPixelSize(13)
            font.setWeight(QFont.DemiBold)
            cell.setFont(font)

        t.setItem(i, j, cell)


def result_table():
    t = table(["测试项目", "单位", "下限", "测量值", "上限", "判定"])
    t.setSelectionMode(QAbstractItemView.NoSelection)
    t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
    t.setColumnWidth(0, 113)
    t.horizontalHeader().setSectionResizeMode(1, QHeaderView.Fixed)
    t.setColumnWidth(1, 49)
    t.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
    t.setColumnWidth(3, 71)
    t.verticalHeader().setSectionResizeMode(QHeaderView.Stretch)
    t.setMinimumSize(416, 211)
    return t


def fill_results(t, plan, results):
    for i, (k, (name, u)) in enumerate(ITEMS.items()):
        d = plan["limits"][k]
        r = results.get(k, {})
        populate(
            t, i, [name, u, d["min"], r.get("value"), d["max"], r.get("verdict")], 3
        )


class Worker(QThread):
    event = Signal(str, object)

    def __init__(self, *args):
        super().__init__()
        self.args = args
        self.stop = threading.Event()

    def run(self):
        try:
            run(*self.args, stop=self.stop, emit=self.event.emit)
        except Exception as exc:
            self.event.emit("error", f"{type(exc).__name__} · {exc}")


class Config(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("设备配置  ·  PyVISA-sim")
        self.resize(540, 580)
        layout = box(self, True, 20)
        t = table(["虚拟仪器", "资源地址", "自检状态"])
        t.setMinimumHeight(227)
        for i, k in enumerate(NAMES):
            populate(t, i, [NAMES[k], ADDRESSES[k], parent.health.get(k, "待自检")])
        layout.addWidget(t)
        form = QFormLayout()
        self.edit = {}
        for key, name, lo, hi, dec, step in [
            ("voltage", "电源电压  (V)", 3, 3.6, 3, 0.01),
            ("temperature", "温控设定  (°C)", -20, 80, 2, 1),
            ("attenuation", "初始衰减  (dB)", 0, 18, 2, 0.5),
            ("step_db", "扫描步长  (dB)", 0.1, 1, 2, 0.1),
            ("timeout_ms", "VISA 超时  (ms)", 50, 5000, 0, 50),
            ("retries", "额外重试次数", 0, 5, 0, 1),
        ]:
            w = QDoubleSpinBox() if dec else QSpinBox()
            if dec:
                w.setDecimals(dec)
            w.setRange(lo, hi)
            w.setSingleStep(step)
            w.setValue(parent.plan[key])
            self.edit[key] = w
            form.addRow(name, w)
        layout.addLayout(form)
        layout.addWidget(
            label("仅调整当前方案，切换或重新加载方案会还原设置。", "mini")
        )
        controls = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        controls.button(QDialogButtonBox.Ok).setText("应用")
        controls.button(QDialogButtonBox.Cancel).setText("取消")
        controls.accepted.connect(self.accept)
        controls.rejected.connect(self.reject)
        layout.addWidget(controls)


class Details(QDialog):
    def __init__(self, parent, row):
        super().__init__(parent)
        rid = row["id"]
        self.setWindowTitle(f"记录 #{rid}  ·  {row['sn']}  ·  第 {row['attempt']} 次")
        self.resize(855, 580)
        layout = box(self, True, 18)
        p = json.loads(row["plan"])
        data = parent.store.detail(rid)
        layout.addWidget(
            label(
                f"{row['status']}    {row['reason'] or STATUS[row['status']]}",
                "section",
            )
        )
        layout.addWidget(
            label(
                f"{row['started']}    {row['station']}    {row['batch']}    {row['model']}    {row['revision']}    {SCENARIOS[row['scenario']]}"
            )
        )
        tabs = QTabWidget()
        t = result_table()
        fill_results(t, p, {r["item"]: r for r in data["results"]})
        tabs.addTab(t, "项目明细")
        if data["samples"]:
            tabs.addTab(HistoryScan(data["samples"], p["target_ber"]), "扫描回放")
        for k, title, cols in [
            ("samples", "灵敏度扫描", ["VOA / dB", "Rx / dBm", "BER", "达标"]),
            ("logs", "测试日志", ["时间", "日志"]),
            ("trace", "SCPI", ["设备", "命令", "应答"]),
        ]:
            grid = table(cols)
            for i, r in enumerate(data[k]):
                values = list(r.values())[1:]
                if k == "samples":
                    values[2] = f"{values[2]:.6g}"
                    values[3] = "是" if values[3] else "否"
                populate(grid, i, values)
            if k == "logs":
                grid.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
                grid.setColumnWidth(0, 215)
            tabs.addTab(grid, title)
        config = QPlainTextEdit(json.dumps(p, ensure_ascii=False, indent=2))
        config.setReadOnly(True)
        tabs.addTab(config, "方案快照")
        layout.addWidget(tabs)
        layout.addLayout(
            line(
                None,
                button("导出此记录", lambda: parent.save(rid)),
                button("关闭", self.accept, "primary"),
            )
        )


class Pages(QStackedWidget):
    def minimumSizeHint(self):
        active = self.currentWidget()
        if active is None:
            return super().minimumSizeHint()
        return active.minimumSizeHint().expandedTo(active.minimumSize())

    def heightForWidth(self, width):
        return self.minimumSizeHint().height()


class Window(QMainWindow):
    def __init__(self, root, data):
        super().__init__()
        self.setWindowTitle("OpticATE   |   光模块自动化测试平台")
        self.root = root
        self.data = data
        self.store = Store(data / "station.db")
        self.store.recover()
        self.worker = self.current = None
        self.health = {}
        self.closing = False
        self.paths = [
            root / "plans" / s for s in ("SFP-LR.json", "SFP-SR.yaml", "SFP-HOT.xlsx")
        ]
        self.plan = load_plan(self.paths[0])
        self.index = 0
        self.setStyleSheet(
            STYLE.replace("__ARROW__", Path(__file__).with_name("down.svg").as_posix())
        )
        base = QWidget()
        base.setObjectName("base")
        self.setCentralWidget(base)
        layout = box(base, True, gap=0)
        nav, n = panel(False, 0, 12, "nav")
        n.setContentsMargins(16, 0, 16, 0)
        nav.setFixedHeight(56)
        self.stationtab = button("测试工位", lambda: self.switch(0), "navbtn")
        self.histtab = button("历史记录", lambda: self.switch(1), "navbtn")
        self.configbtn = button("设备配置", self.configure, "tool")
        self.importbtn = button("导入方案", self.import_plan, "tool")
        self.exportbtn = button("导出结果", lambda: self.save(self.current), "tool")
        for w, name in [
            (self.stationtab, "back"),
            (self.histtab, "history"),
            (self.configbtn, "settings"),
            (self.importbtn, "open"),
            (self.exportbtn, "export"),
        ]:
            w.setIcon(icon(name))
            w.setIconSize(QSize(18, 18))
        self.brand = label("OpticATE", "brand")
        insert(
            n,
            label("光模块自动化测试", "big"),
            self.brand,
            None,
            self.importbtn,
            self.configbtn,
            self.exportbtn,
            self.histtab,
            self.stationtab,
        )
        layout.addWidget(nav)
        self.stack = Pages()
        self.stack.addWidget(self.workpage())
        self.stack.addWidget(self.historypage())
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setWidget(self.stack)
        layout.addWidget(self.scroll, 1)
        foot, f = panel(False, 0, 15, "foot")
        f.setContentsMargins(16, 8, 16, 8)
        self.healthlabel = label("设备待自检", "mini")
        self.clock = label("", "mini")
        self.clock.setMinimumWidth(55)
        self.state = label()
        self.msg = label("", "mini")
        self.msg.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.msg.setWordWrap(True)
        self.msg.setMaximumHeight(45)
        self.link = label("", "mini")
        self.link.setMaximumWidth(275)
        self.stopkey = button("停止测试", self.cancel, "stop")
        self.stopkey.setVisible(False)
        self.scroll.verticalScrollBar().valueChanged.connect(self.update_stop)
        self.scroll.verticalScrollBar().rangeChanged.connect(self.update_stop)
        insert(
            f,
            self.state,
            self.msg,
            self.stopkey,
            self.link,
            self.healthlabel,
            self.clock,
        )
        f.setStretch(1, 1)
        layout.addWidget(foot)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        self.tick()
        self.sn.setText(self.fresh())
        self.load(0)
        self.switch(0)
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1320, screen.width() - 24), min(834, screen.height() - 58))

    def tick(self):
        self.clock.setText(QTime.currentTime().toString("HH:mm:ss"))

    def workpage(self):
        page = QWidget()
        page.setMinimumWidth(784)
        outer = box(page, gap=0)
        self.side, s = panel(True, 0, 10, "side")
        self.side.setFixedWidth(266)
        s.setContentsMargins(18, 17, 18, 16)
        outer.addWidget(self.side)
        s.addLayout(line(label("测试参数", "section"), None, label("自动仿真", "mini")))
        self.model = label("", "cap")
        self.model.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        s.addWidget(self.model)
        self.combo = QComboBox()
        self.combo.addItems([p.stem for p in self.paths])
        self.combo.activated.connect(self.load)
        self.sn = QLineEdit()
        self.sn.setObjectName("productSN")
        self.sn.setPlaceholderText("扫描或输入 SN")
        self.sn.returnPressed.connect(
            lambda: self.begin(False) if self.start.isEnabled() else None
        )
        self.sn.textChanged.connect(self.sync_sn)
        self.batch = QLineEdit(date.today().strftime("LOT-%y%m%d"))
        self.station = QLineEdit("Station-01")
        self.scenario = QComboBox()
        self.scenario.addItems(list(SCENARIOS.values()))
        self.scenario.setObjectName("scenario")
        self.scenario.currentIndexChanged.connect(self.sync_sn)
        self.batch.textEdited.connect(self.sync_sn)
        self.station.textEdited.connect(self.sync_sn)
        for title, w in [
            ("测试方案", self.combo),
            ("产品 SN", self.sn),
            ("测试批次", self.batch),
            ("工位编号", self.station),
            ("仿真场景", self.scenario),
        ]:
            w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            w.setMinimumWidth(80)
            s.addLayout(col(label(title, "mini"), w))
        self.start = button("开始测试", lambda: self.begin(False), "primary")
        self.start.setIcon(icon("play", WHITE))
        self.stop = button("停止", self.cancel, "stop")
        self.again = button("复测", lambda: self.begin(True))
        self.again.setIcon(icon("repeat"))
        self.nextbtn = button("下一件", self.next_sn)
        self.nextbtn.setIcon(icon("next"))
        for w in (self.start, self.stop):
            w.setFixedHeight(40)
        self.stop.setFixedWidth(58)
        s.addSpacing(4)
        s.addLayout(line(self.start, self.stop))
        second = line(self.again, self.nextbtn)
        second.setStretch(0, 1)
        second.setStretch(1, 1)
        s.addLayout(second)
        s.addSpacing(4)
        rule = QFrame()
        rule.setObjectName("rule")
        rule.setFixedHeight(1)
        s.addWidget(rule)
        s.addLayout(
            line(label("仪器设定", "section"), None, label("PyVISA-sim", "mini"))
        )
        self.setvals = []
        self.setrows = []
        for title in ["电源 / 温控", "衰减 / 步长", "超时 / 重试"]:
            val = label("", "current")
            self.setvals.append(val)
            name = label(title, "mini")
            self.setrows.append((name, val))
            s.addLayout(line(name, None, val))
        s.addStretch()
        self.mainarea = box(vertical=True, gap=16)
        m = self.mainarea
        m.setContentsMargins(24, 16, 24, 8)
        outer.addLayout(m, 1)
        metrics = box(gap=12)
        self.values = {}
        for k in ("tx", "rx", "sens", "status"):
            name, unit = ITEMS[k] if k != "status" else ("测试判定", "")
            val = label("—", "value")
            self.values[k] = val
            val.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            val.setMinimumHeight(38)
            if k != "tx":
                divider = QFrame(objectName="rule")
                divider.setFixedWidth(1)
                metrics.addWidget(divider)
            metrics.addLayout(col(label(name, "cap"), val), 1)
        m.addLayout(metrics)
        self.pair = box(gap=26)
        left, a = panel(True, 0, 10)
        self.grid = result_table()
        self.count = label("0 / 6", "current")
        self.rev = label("", "mini")
        self.progress = QProgressBar()
        self.progress.setRange(0, 6)
        self.progress.setFixedSize(78, 4)
        self.progress.setTextVisible(False)
        a.addLayout(
            line(
                label("规格判定", "section"), None, self.rev, self.progress, self.count
            )
        )
        a.addWidget(self.grid, 1)
        right, b = panel(True, 0, 5)
        self.target = label("", "mini")
        self.chart = Chart()
        self.reading = label("", "mini")
        self.reading.setAlignment(Qt.AlignCenter)
        self.reading.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.reading.setMinimumHeight(19)
        b.addLayout(line(label("误码率扫描", "section"), None, self.target))
        b.addWidget(self.chart, 1)
        b.addWidget(self.reading)
        self.pair.addWidget(left, 53)
        self.pair.addWidget(right, 47)
        m.addLayout(self.pair, 6)
        self.power = Chart(True)
        self.replay = Replay(self.chart, self.power)
        self.log = QPlainTextEdit()
        self.log.setMinimumHeight(70)
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(500)
        self.log.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.graphbtn = button("扫描曲线", lambda: self.lower_tab(0), "text")
        self.logbtn = button("测试日志", lambda: self.lower_tab(1), "text")
        for w in (self.graphbtn, self.logbtn):
            w.setCheckable(True)
        self.bottomtitle = label("", "section")
        self.livetext = label("", "mini")
        self.livetext.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.livetext.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row = line(self.bottomtitle, self.livetext, self.graphbtn, self.logbtn)
        row.setStretch(1, 1)
        m.addLayout(row)
        self.lower = QStackedWidget()
        self.lower.addWidget(self.power)
        self.lower.addWidget(self.log)
        self.lower.setMinimumHeight(108)
        m.addWidget(self.lower, 4)
        m.addWidget(self.replay)
        self.lower_tab(0)
        self.locked = [
            self.sn,
            self.batch,
            self.station,
            self.scenario,
            self.combo,
            self.importbtn,
            self.configbtn,
            self.nextbtn,
        ]
        return page

    def lower_tab(self, i):
        self.bottomtitle.setText("测试日志" if i else "接收光功率 / dBm")
        self.graphbtn.setChecked(i == 0)
        self.logbtn.setChecked(i == 1)
        self.lower.setCurrentIndex(i)
        self.show_latest()

    def show_latest(self):
        text = "" if self.lower.currentIndex() else self.livetext.toolTip()
        self.livetext.setText(
            self.livetext.fontMetrics().elidedText(
                text, Qt.ElideRight, max(60, self.livetext.width() - 5)
            )
        )

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not hasattr(self, "pair"):
            return
        w, h = self.width(), self.height()
        narrow = w < 1090
        self.side.setFixedWidth(max(212, min(300, round(w * 0.21))))
        self.brand.setVisible(w >= 924)
        self.link.setVisible(w >= 1024)
        self.clock.setVisible(w >= 884)
        self.pair.setDirection(
            QHBoxLayout.TopToBottom if narrow else QHBoxLayout.LeftToRight
        )
        self.pair.setSpacing(16 if narrow else 24)
        self.mainarea.setContentsMargins(
            16 if w < 1170 else 24, 16, 16 if w < 1170 else 24, 8
        )
        self.mainarea.setSpacing(8 if h < 770 else 16)
        self.stack.widget(0).setMinimumHeight(856 if narrow else 604)
        self.side.layout().setSpacing(8 if h < 770 else 12)
        self.side.layout().setContentsMargins(
            12 if w < 1160 else 16, 16, 12 if w < 1160 else 16, 16
        )
        for val in self.values.values():
            val.setStyleSheet(
                f'font: 600 {24 if w < 1120 else 28}px "Segoe UI","Microsoft YaHei UI";'
            )
        self.update_readings()
        QTimer.singleShot(0, self.update_stop)

    def update_readings(self):
        for key in ("tx", "rx", "sens"):
            x = self.results.get(key, {}).get("value")
            val = self.values[key]
            c = RED if self.results.get(key, {}).get("verdict") == "FAIL" else INK
            val.setTextFormat(Qt.RichText)
            val.setText(
                f'<span style="color:{c}">{fmt(x)}</span> <span style="font-size:13px;color:{MUTED}">dBm</span>'
            )

    def update_settings(self):
        p = self.plan
        self.model.setText(f"{p['model']}    ·    {p['revision']}")
        self.model.setToolTip(self.model.text())
        self.rev.setText("含边界值")
        for val, text in zip(
            self.setvals,
            [
                f"{p['voltage']:g} V  /  {p['temperature']:g} °C",
                f"{p['attenuation']:g} dB  /  {p['step_db']:g} dB",
                f"{p['timeout_ms']} ms  /  {p['retries']} 次",
            ],
        ):
            val.setText(text)
        self.update_readings()

    def fresh(self):
        n = self.store.stats()["total"] + 1
        while self.store.last(f"DEMO-{n:05d}"):
            n += 1
        return f"DEMO-{n:05d}"

    def next_sn(self):
        self.scenario.setCurrentIndex(0)
        self.sn.setText(self.fresh())
        self.sn.selectAll()
        self.sn.setFocus()

    def sync_sn(self):
        if self.worker:
            return
        self.health = {}
        self.healthlabel.setText("设备待自检")
        self.reset()
        prev = self.store.last(self.sn.text().strip().upper())
        self.again.setEnabled(bool(prev))
        self.start.setEnabled(not prev)
        if prev:
            self.banner(
                "READY",
                f"已有 {prev['attempt']} 条记录，上次 #{prev['id']}  {prev['status']}，请使用复测",
            )
        self.link.setText(
            f"上次  #{prev['id']}  ·  {prev['started'][:16]}"
            if prev
            else "新序列号  ·  首测"
        )

    def reset(self):
        self.current = None
        self.results = {}
        self.grid.clearContents()
        fill_results(self.grid, self.plan, {})
        self.replay.reset(self.plan["target_ber"])
        self.livetext.clear()
        self.livetext.setToolTip("")
        self.target.setTextFormat(Qt.RichText)
        self.target.setText(
            f"<span style='color:{TRACE}'>━</span> BER　<span style='color:{REF}'>┄</span> 门限 {self.plan['target_ber']:g}"
        )
        self.reading.setText("等待扫描")
        self.count.setText("0 / 6")
        self.progress.setValue(0)
        self.exportbtn.setEnabled(False)
        self.stop.setEnabled(False)
        self.log.clear()
        self.lower_tab(0)
        self.log.setPlaceholderText(
            "就绪。开始测试后，将自动连接 6 台虚拟仪器并记录测试过程。"
        )
        self.banner("READY", "请核对产品信息和测试方案")
        self.update_settings()

    def banner(self, status, reason):
        text = {
            "READY": "待测试",
            "RUNNING": "测试中",
            "INCOMPLETE": "未完成",
            "ERROR": "设备异常",
        }.get(status, status)
        c = COLORS[status]
        self.state.setText(status if status not in ("READY", "RUNNING") else text)
        self.state.setStyleSheet(f"font-weight:600;color:{c};")
        val = self.values["status"]
        val.setTextFormat(Qt.RichText)
        val.setText(
            f'<span style="color:{c};font-size:24px;font-weight:600">{text}</span>'
        )
        self.msg.setText(reason)
        self.msg.setToolTip(reason)
        self.progress.setStyleSheet(
            "QProgressBar::chunk{background:" + c + ";border-radius:2px;}"
        )

    def load(self, i):
        try:
            p = load_plan(self.paths[i])
        except Exception as exc:
            self.combo.setCurrentIndex(self.index)
            QMessageBox.warning(self, "方案无效，已保留原方案", str(exc))
            return False
        self.index = i
        self.combo.setCurrentIndex(i)
        self.plan = p
        self.sync_sn()
        return True

    def import_plan(self):
        file, _ = QFileDialog.getOpenFileName(
            self,
            "导入测试方案",
            str(self.root / "plans"),
            "测试方案 (*.yaml *.yml *.json *.xlsx)",
        )
        if not file:
            return
        self.paths.append(Path(file))
        self.combo.addItem(Path(file).stem)
        if not self.load(len(self.paths) - 1):
            self.combo.removeItem(len(self.paths) - 1)
            self.paths.pop()

    def configure(self):
        dialog = Config(self)
        if dialog.exec():
            candidate = copy.deepcopy(self.plan)
            candidate.update({k: w.value() for k, w in dialog.edit.items()})
            try:
                validate(candidate)
            except Exception as exc:
                QMessageBox.warning(self, "参数无效，已保留原方案", str(exc))
                return
            self.plan = candidate
            self.sync_sn()

    def begin(self, retest):
        if self.worker:
            return
        p = copy.deepcopy(self.plan)
        sn = self.sn.text().strip().upper()
        scenario = list(SCENARIOS)[self.scenario.currentIndex()]
        try:
            rid = self.store.start(
                p,
                sn,
                self.batch.text().strip(),
                self.station.text().strip(),
                scenario,
                retest,
            )
        except Exception as exc:
            self.banner("READY", str(exc))
            return
        self.reset()
        self.sn.deselect()
        self.current = rid
        self.link.setText(f"#{rid}   ·   {'复测' if retest else '首测'}   ·   {sn}")
        self.health = {}
        self.healthlabel.setText("正在自检…")
        self.worker = Worker(self.store, rid, p, sn, scenario)
        self.worker.event.connect(self.event_received)
        self.worker.finished.connect(self.complete)
        for w in self.locked + [self.start, self.again]:
            w.setEnabled(False)
        self.stop.setEnabled(True)
        self.worker.start()
        self.update_stop()

    def update_stop(self):
        self.stopkey.setVisible(
            bool(
                self.worker
                and self.stop.isEnabled()
                and (
                    self.stack.currentIndex()
                    or not self.scroll.viewport()
                    .rect()
                    .contains(
                        self.stop.mapTo(
                            self.scroll.viewport(), self.stop.rect().center()
                        )
                    )
                )
            )
        )

    def cancel(self):
        if self.worker:
            self.worker.stop.set()
            self.stop.setEnabled(False)
            self.update_stop()

    def event_received(self, k, v):
        if k == "phase":
            self.banner("RUNNING", v)
        if k == "online":
            self.health = {n: "自检通过" for n in NAMES}
            self.healthlabel.setText("●  6 / 6  自检通过")
        if k == "log":
            self.log.appendPlainText(f"{v[0][11:]}    {v[1]}")
            self.livetext.setToolTip(v[1])
            self.show_latest()
        if k == "item":
            self.banner("RUNNING", f"正在测量  ·  {ITEMS[v][0]}")
            self.results[v] = {"verdict": "测量中"}
            fill_results(self.grid, self.plan, self.results)
        if k == "result":
            _, key, _, x, _, _, status, _ = v
            self.results[key] = {"value": x, "verdict": status}
            fill_results(self.grid, self.plan, self.results)
            self.update_readings()
            self.progress.setValue(len(self.results))
            self.count.setText(f"{len(self.results)} / 6")
        if k == "sample":
            self.replay.add(v)
            self.reading.setText(f"正在扫描   ·   已采集 {len(self.chart.points)} 个点")
        if k in ("done", "error"):
            if k == "error" and self.current is not None:
                try:
                    self.store.write(
                        "UPDATE runs SET finished=datetime('now','localtime'),status='ERROR',reason=? WHERE id=? AND status='RUNNING'",
                        (str(v), self.current),
                    )
                except Exception:
                    pass
            self.livetext.setToolTip("")
            self.show_latest()
            status, reason = v if k == "done" else ("INCOMPLETE", v)
            if status in ("PASS", "FAIL") and len(self.chart.points) >= 2:
                a, last = self.chart.points[-2:]
                self.reading.setText(
                    f"最后达标  {a[1]:g} dBm    ·    首次超限  {last[1]:g} dBm"
                )
            if status in ("ERROR", "INCOMPLETE"):
                self.lower_tab(1)
                self.reading.setText(
                    "扫描中断，已保留采样点" if self.chart.points else "未完成扫描"
                )
            self.banner(
                status, STATUS[status] + "   " + (reason or "全部 6 项符合规格")
            )
            if status == "ERROR":
                self.healthlabel.setText("●  设备异常")
                if "功率计" in reason:
                    self.health["OPM"] = "异常"
            elif not self.health:
                self.healthlabel.setText("自检未完成")
            for r in self.results.values():
                if r["verdict"] == "测量中":
                    r["verdict"] = "异常" if status == "ERROR" else "中断"
            fill_results(self.grid, self.plan, self.results)

    def complete(self):
        self.replay.enable()
        self.worker.deleteLater()
        self.worker = None
        self.update_stop()
        for w in self.locked + [self.again, self.exportbtn]:
            w.setEnabled(True)
        self.stop.setEnabled(False)
        if self.stack.currentIndex():
            self.refresh()
        if self.closing:
            self.close()

    def closeEvent(self, e):
        if self.worker:
            self.closing = True
            self.cancel()
            e.ignore()
        else:
            e.accept()

    def historypage(self):
        page = QWidget()
        lay = box(page, True, 20, 14)
        self.query = QLineEdit()
        self.query.setPlaceholderText("搜索 SN 或批次")
        self.query.setMinimumWidth(240)
        self.filter = QComboBox()
        self.filter.addItems(["全部状态", *STATUS])
        self.query.textChanged.connect(self.refresh)
        self.filter.currentIndexChanged.connect(self.refresh)
        lay.addLayout(
            line(
                label("历史记录", "big"),
                None,
                self.query,
                self.filter,
                button("导出全部", lambda: self.save(None), "primary"),
            )
        )
        self.metrics = []
        row = box()
        for name, c in [
            ("首测通过率", TEAL),
            ("有效测试通过率", BLUE),
            ("产品不合格", COLORS["FAIL"]),
            ("设备异常", COLORS["ERROR"]),
            ("测试未完成", COLORS["INCOMPLETE"]),
        ]:
            f, l = panel(True, 2, 5)
            val = label()
            val.setStyleSheet(f'font: 23px "Segoe UI";color:{c};')
            self.metrics.append(val)
            insert(l, label(name, "mini"), val)
            row.addWidget(f, 3 if len(self.metrics) < 3 else 2)
        lay.addLayout(row)
        lay.addWidget(
            label(
                "全站统计   ·   分母只含 PASS 和 FAIL，首测只取每个 SN 的第一次记录。搜索只筛选下方列表。",
                "mini",
            )
        )
        f, l = panel(pad=0)
        self.history = table(
            ["编号", "测试时间", "产品 SN", "型号", "批次", "次数", "仿真场景", "状态"]
        )
        self.history.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.history.setColumnWidth(0, 60)
        self.history.horizontalHeader().setSectionResizeMode(1, QHeaderView.Fixed)
        self.history.setColumnWidth(1, 164)
        self.history.horizontalHeader().setMinimumSectionSize(55)
        self.history.setColumnWidth(0, 56)
        for i, width in [(3, 62), (5, 68), (7, 106)]:
            self.history.horizontalHeader().setSectionResizeMode(i, QHeaderView.Fixed)
            self.history.setColumnWidth(i, width)
        self.history.cellDoubleClicked.connect(lambda *_: self.details())
        self.history.itemSelectionChanged.connect(self.selected)
        self.reason = label("", "mini")
        self.reason.setWordWrap(True)
        self.reason.setMinimumWidth(300)
        l.addWidget(self.history)
        l.addLayout(
            line(
                self.reason,
                None,
                button("载入 SN", self.recall),
                button("查看详情", self.details),
            )
        )
        lay.addWidget(f, 1)
        return page

    def switch(self, i):
        self.stack.setCurrentIndex(i)
        self.stack.updateGeometry()
        self.update_stop()
        self.stationtab.setVisible(bool(i))
        self.histtab.setVisible(not i)
        for w in [self.importbtn, self.configbtn, self.exportbtn]:
            w.setVisible(not i)
        if i:
            self.replay.pause()
        self.scroll.verticalScrollBar().setValue(0)
        if i:
            self.refresh()

    def refresh(self):
        self.rows = self.store.history(
            self.query.text().strip(),
            self.filter.currentText() if self.filter.currentIndex() else "",
        )
        t = self.history
        t.setRowCount(0)
        for i, r in enumerate(self.rows):
            populate(
                t,
                i,
                [
                    r["id"],
                    r["started"][:19],
                    r["sn"],
                    r["model"],
                    r["batch"],
                    "首测" if r["attempt"] == 1 else f"复测 {r['attempt'] - 1}",
                    SCENARIOS[r["scenario"]],
                    r["status"],
                ],
            )
        if self.rows:
            t.selectRow(0)
        else:
            self.reason.setText("暂无记录")
        d = self.store.stats()

        def percent(a, b):
            return f"{a / b:.1%}   ({a}/{b})" if b else "—"

        for w, x in zip(
            self.metrics,
            [
                percent(d["first_pass"], d["first_valid"]),
                percent(d["passed"], d["valid"]),
                d["failed"],
                d["errors"],
                d["incomplete"],
            ],
        ):
            w.setText(str(x or 0))

    def chosen(self):
        i = self.history.currentRow()
        if 0 <= i < len(self.rows):
            return self.rows[i]

    def selected(self):
        row = self.chosen()
        if row:
            self.reason.setText(row["reason"] or STATUS[row["status"]])
            self.reason.setToolTip(self.reason.text())

    def details(self):
        row = self.chosen()
        if row:
            Details(self, row).exec()

    def recall(self):
        row = self.chosen()
        if not row:
            return
        if self.worker:
            QMessageBox.information(self, "工位忙", "请等待本次测试完成")
            return
        self.plan = json.loads(row["plan"])
        self.combo.setPlaceholderText(f"快照 #{row['id']}")
        self.combo.setCurrentIndex(-1)
        self.index = -1
        self.sn.setText(row["sn"])
        self.batch.setText(row["batch"])
        self.scenario.setCurrentIndex(0)
        self.sync_sn()
        self.switch(0)

    def save(self, rid):
        if self.worker:
            QMessageBox.information(self, "工位忙", "请等待测试完成后再导出")
            return
        name = "OpticATE-" + (str(rid) if rid else "all") + ".xlsx"
        path, _ = QFileDialog.getSaveFileName(
            self, "导出测试结果", str(Path.home() / name), "Excel (*.xlsx)"
        )
        if path:
            try:
                if Path(path).resolve() in [p.resolve() for p in self.paths]:
                    raise ValueError("请勿覆盖测试方案")
                export(self.store, path, rid)
            except Exception as exc:
                QMessageBox.warning(self, "导出失败", str(exc))
            else:
                QMessageBox.information(self, "已导出", path)
