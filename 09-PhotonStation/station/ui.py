import re
from datetime import datetime

import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QHeaderView,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QStackedWidget,
)

from .controls import Combo, Position, ShortLabel, decorate, icon, readout, rule, switch
from .engine import BOUNDS, MODES
from .jobs import Job
from .process import Process
from .store import export
from .theme import (
    AMBER,
    BLUE,
    INK,
    MUTED,
    PATH,
    POINT,
    PRIMARY,
    RED,
    STYLE,
    TEAL,
    WHITE,
)
from .widgets import box, btn, fill, graph, label, row, table


class Window(QMainWindow, Process):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.current = None
        self.job = None
        self.path = None
        self.setWindowTitle("PhotonStation  |  光通信器件自动耦合与光电性能测试平台")
        self.setStyleSheet(STYLE)
        self.resize(1350, 896)
        self.setWindowIcon(icon("logo", PRIMARY))
        host, l = box(style="canvas", pad=0, gap=0)
        self.setCentralWidget(host)
        self.setMinimumSize(580, 480)
        bar, h = box(True, "bar", 0, 5)
        h.setContentsMargins(16, 12, 16, 12)
        logo = label()
        logo.setPixmap(icon("logo", PRIMARY).pixmap(26, 26))
        h.addWidget(logo)
        self.brand = label("PhotonStation", "brand")
        h.addWidget(self.brand)
        h.addSpacing(15)
        self.nav = []
        self.pages = QStackedWidget()
        self.titles = ["测试工位", "产品与方案", "公差与 DOE", "过程监控", "历史追溯"]
        for i, (title, key) in enumerate(
            zip(self.titles, ["station", "plan", "doe", "spc", "history"])
        ):
            b = decorate(btn(title, lambda n=i: self.goto(n), "nav"), key)
            b.setCheckable(True)
            b.setToolTip(title)
            b.setAccessibleName(title)
            self.nav.append(b)
            h.addWidget(b)
        h.addStretch()
        self.drawer = decorate(
            btn("工位配置", self.toggle_side, "link"), "side", PRIMARY, 18
        )
        self.drawer.setToolTip("展开或收起工位配置")
        h.addWidget(self.drawer)
        self.quick = decorate(btn("开始测试", self.quick_action, "go"), "start", WHITE)
        self.quick.hide()
        h.addWidget(self.quick)
        l.addWidget(bar)
        l.addWidget(self.pages, 1)
        self.message = ShortLabel()
        foot, h = box(True, "foot", 0, 12)
        h.setContentsMargins(16, 8, 16, 8)
        self.badge = label("●   虚拟仪器", "sub")
        self.badge.setStyleSheet(f"color:{PRIMARY};font-weight:600")
        h.addWidget(self.badge)
        h.addWidget(self.message, 1)
        self.sn_ref = label("", "sub")
        self.sn_ref.setMaximumWidth(140)
        h.insertWidget(1, self.sn_ref)
        self.open = decorate(
            btn("打开导出目录", self.open_dir, "link"), "folder", PRIMARY
        )
        self.open.hide()
        h.addWidget(self.open)
        self.source_label = label("PyVISA-sim    /    4 台仪器", "sub")
        h.addWidget(self.source_label)
        l.addWidget(foot)
        self.pages.addWidget(self.station())
        for page in (self.settings(), self.make_doe(), self.make_spc(), self.history()):
            page.setMinimumWidth(920)
            self.pages.addWidget(self.scroller(page))

        self.product.currentTextChanged.connect(self.load_plan)
        self.product.activated.connect(self.clear)
        self.sn.textEdited.connect(self.clear)
        self.lot.textEdited.connect(self.clear)
        self.product.addItems(store.plans())
        self.clear()
        self.goto(0)
        self.next_sn()
        self.info("就绪   ·   输入产品序列号后按回车开始。所有读数均为仿真值。")

    def info(self, msg, error=False):
        self.message.setText(msg)
        self.message.setStyleSheet("color:" + (RED if error else MUTED))

    def goto(self, i):
        for j, b in enumerate(self.nav):
            b.setChecked(j == i)
        self.pages.setCurrentIndex(i)
        self.adapt()
        if i != 0:
            self.pause()
        if i == 2:
            self.show_doe()
        if i == 3:
            self.show_spc()
        if i == 4:
            self.refresh()

    @staticmethod
    def scroller(content):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        return scroll

    def show_sn(self, sn):
        self.sn_ref.setText(
            self.sn_ref.fontMetrics().elidedText(sn, Qt.ElideMiddle, 135)
        )
        self.sn_ref.setToolTip(sn)

    def quick_action(self):
        if self.stop.isEnabled():
            self.cancel()
        else:
            self.start()

    def toggle_side(self):
        self.show_side = self.sidebar.isHidden()
        self.adapt()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "work"):
            self.adapt()

    def adapt(self):
        width = self.width()
        narrow = width < 1080
        if self.narrow != narrow:
            self.show_side = not narrow
            self.narrow = narrow
        self.brand.setVisible(width >= 865)
        self.source_label.setVisible(width >= 870)
        for i, b in enumerate(self.nav):
            b.setText(
                self.titles[i]
                if width >= 990
                else ["工位", "方案", "DOE", "监控", "追溯"][i]
                if width >= 720
                else ""
            )
        station = self.pages.currentIndex() == 0
        self.drawer.setVisible(station)
        self.drawer.setText("收起配置" if self.show_side else "工位配置")
        self.sidebar.setVisible(self.show_side)
        running = self.stop.isEnabled()
        self.quick.setVisible(
            (station and not self.show_side)
            or (running and (not station or self.height() < 610))
        )
        self.quick.setText("停止测试" if running else "开始测试")
        decorate(self.quick, "stop" if running else "start", WHITE)
        available = width - (262 if self.show_side else 0)
        columns = 2 if available < 810 else 4
        if columns != self.columns:
            self.columns = columns
            for i, item in enumerate(self.readouts):
                item.setObjectName("column" if i % columns else "first")
                item.layout().setContentsMargins(16 if i % columns else 0, 0, 0, 0)
                item.style().unpolish(item)
                item.style().polish(item)
                self.strip.addWidget(item, i // columns, i % columns)
                self.strip.setColumnStretch(i, int(i < columns))
            for i, item in enumerate(self.panels):
                self.plots.addWidget(item, i // (columns // 2), i % (columns // 2))
            self.plots.setColumnStretch(1, int(columns == 4))
            for i in range(4):
                self.plots.setRowStretch(
                    i, (6 if i == 0 else 5) if i < 8 // columns else 0
                )
            self.work.setMinimumSize(
                410 if columns == 2 else 775, 1000 if columns == 2 else 520
            )
        # On small screens the controls take the full width while editing.
        self.workspace.setVisible(not (width < 715 and self.show_side))
        self.sidebar.setFixedWidth(width if width < 715 else 262)
        self.sn_ref.setVisible(station and not self.show_side)
        self.left.layout().setContentsMargins(16, 12, 16, 16)

    def station(self):
        page, h = box(True, "canvas", 0, 0)
        self.narrow = self.columns = None
        self.left, v = box(style="side", pad=18, gap=6)
        self.sidebar = self.scroller(self.left)
        self.sidebar.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        h.addWidget(self.sidebar)
        self.product = Combo()
        self.lot = QLineEdit(datetime.now().strftime("LOT-%Y%m%d"))
        self.sn = QLineEdit()
        self.sn.returnPressed.connect(self.start)
        self.sn.textChanged.connect(self.show_sn)
        self.mode = Combo()
        for k, title in MODES.items():
            self.mode.addItem(title, k)
        v.addWidget(
            row(
                label("工位配置", "title"),
                None,
                btn("编辑方案", lambda: self.goto(1), "link"),
            )
        )
        self.hint = label("", "sub")
        v.addWidget(self.hint)
        v.addSpacing(4)
        for name, w in [
            ("产品型号", self.product),
            ("批次号", self.lot),
            ("产品序列号  SN", self.sn),
            ("仿真场景", self.mode),
        ]:
            w.setAccessibleName(name)
            w.setMinimumWidth(0)
            w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            v.addWidget(label(name, "sub"))
            v.addWidget(w)
        v.addSpacing(6)
        self.go = decorate(btn("开始测试", self.start, "go"), "start", WHITE, 17)
        self.stop = decorate(btn("停止", self.cancel), "stop", RED)
        self.stop.setEnabled(False)
        self.stop.setFixedHeight(37)
        self.retry = btn("复测", self.retest)
        self.next = btn("下一件", self.next_sn)
        action, a = box(True, "", 0, 8)
        a.addWidget(self.go, 1)
        a.addWidget(self.stop)
        v.addWidget(action)
        v.addWidget(row(self.retry, self.next))
        self.output = decorate(btn("导出本次结果", self.write_files), "export", PRIMARY)
        v.addWidget(self.output)
        v.addSpacing(10)
        v.addWidget(rule())
        v.addSpacing(5)
        self.state = label("待测试", "title")
        self.count = label("", "sub")
        v.addWidget(row(self.state, None, self.count))
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(4)
        v.addWidget(self.progress)
        self.note_run = label("", "sub")
        self.note_run.setWordWrap(True)
        v.addWidget(self.note_run)
        v.addSpacing(12)
        v.addWidget(row(label("平台位置", "title"), None, label("μm", "sub")))
        self.position = Position()
        v.addWidget(self.position)
        v.addStretch(1)
        self.work, layout = box(style="canvas", pad=0, gap=12)
        layout.setContentsMargins(24, 16, 24, 8)
        self.work_scroll = self.scroller(self.work)
        self.workspace, workspace = box(style="canvas", pad=0, gap=0)
        workspace.addWidget(self.work_scroll, 1)
        h.addWidget(self.workspace, 1)
        self.kpi = {}
        self.strip = QGridLayout()
        self.strip.setSpacing(16)
        self.readouts = []
        for k, name, unit in [
            ("loss", "固化损耗", "dB"),
            ("power", "40 mA 光功率", "mW"),
            ("ith", "阈值电流", "mA"),
            ("slope", "斜率效率", "W/A"),
        ]:
            item, self.kpi[k] = readout(name, unit)
            self.readouts.append(item)
        layout.addLayout(self.strip)
        self.plots = QGridLayout()
        self.plots.setHorizontalSpacing(24)
        self.plots.setVerticalSpacing(16)
        self.plots.setColumnStretch(0, 1)
        self.graphs, self.curves, self.notes, self.panels = [], [], [], []
        scan = QStackedWidget()
        self.scan = scan
        for j, args in enumerate(
            [
                ("XY 寻峰轨迹", "X / μm", "Y / μm", PATH),
                ("耦合光功率", "采样序号", "功率 / mW", BLUE),
                (None, "驱动电流 / mA", "功率 / mW", BLUE),
                (None, "驱动电流 / mA", "电压 / V", TEAL),
            ]
        ):
            f, g, c, n = graph(*args, pad=0)
            self.graphs.append(g)
            self.curves.append(c)
            if n is not None:
                self.notes.append(n)
            if j < 2:
                self.panels.append(f)
            else:
                scan.addWidget(f)
        self.curves[0].setPen(pg.mkPen(PATH, width=1.4))
        self.dots = self.graphs[0].plot(
            pen=None, symbol="o", symbolSize=5, symbolBrush=PATH, symbolPen=None
        )
        self.marker = self.graphs[0].plot(
            pen=None, symbol="o", symbolSize=11, symbolBrush=POINT, symbolPen="w"
        )
        self.envelope = self.graphs[1].plot(
            pen=pg.mkPen(AMBER, width=1.7, style=Qt.DashLine)
        )
        self.graphs[1].setToolTip("蓝线为仿真功率，橙色虚线为累计峰值")
        scan_box, sv = box(style="", pad=0, gap=3)
        tabs, self.scan_tabs = switch(["L–I", "V–I"], scan.setCurrentIndex)
        self.scan_value = label("", "sub")
        scan.currentChanged.connect(self.update_scan_label)
        sv.addWidget(row(label("光电扫描", "title"), None, self.scan_value, tabs))
        sv.addWidget(scan, 1)
        self.panels.append(scan_box)
        detail, d = box(style="", pad=0, gap=8)
        self.checks = QStackedWidget()
        tabs, self.check_tabs = switch(["规格判定", "DDM"], self.checks.setCurrentIndex)
        self.outcome = label("待测试", "title")
        d.addWidget(row(self.outcome, None, tabs))
        self.results = table(["项目", "测量值", "单位", "规格范围", "判定"])
        self.checks.addWidget(self.results)
        diag_frame, dv = box(style="", pad=0, gap=4)
        self.frame = label("等待采样", "mono")
        self.diag = table(["通道", "值", "单位", "判定"])
        dv.addWidget(self.diag, 1)
        dv.addWidget(self.frame)
        self.checks.addWidget(diag_frame)
        d.addWidget(self.checks, 1)
        detail.setMinimumHeight(233)
        self.panels.append(detail)
        layout.addLayout(self.plots, 1)
        self.play = decorate(
            btn("寻峰回放", self.toggle_play, "link"), "start", PRIMARY
        )
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setAccessibleName("寻峰采样点")
        self.play_count = label("— / —", "number")
        self.timer = QTimer(self)
        self.timer.setInterval(85)
        self.timer.timeout.connect(
            lambda: self.slider.setValue(self.slider.value() + 1)
        )
        self.slider.sliderPressed.connect(self.pause)
        self.slider.valueChanged.connect(self.scrub)
        transport = row(self.play, self.slider, self.play_count)
        transport.layout().setContentsMargins(21, 5, 23, 8)
        workspace.addWidget(transport)
        return page

    def pause(self):
        self.timer.stop()
        self.play.setText("寻峰回放")
        decorate(self.play, "start", PRIMARY)

    def toggle_play(self):
        if self.timer.isActive():
            self.pause()
        elif self.current and self.trace:
            if self.slider.value() >= len(self.trace):
                self.slider.setValue(1)
            self.play.setText("暂停回放")
            decorate(self.play, "stop", PRIMARY)
            self.timer.start()

    def scrub(self, n):
        if not self.current or not self.trace or n < 1:
            return
        self.plot_trace(n)
        if n >= len(self.trace):
            self.pause()

    def settings(self):
        page, h = box(True, "canvas", 4, 16)
        f, v = box(pad=22, gap=12)
        h.addWidget(f, 1)
        v.addWidget(label("产品与方案   /   保存同名方案会更新后续测试参数", "title"))
        self.name = QLineEdit()
        self.wave = Combo()
        self.wave.addItems(["1310", "1550"])
        form = QFormLayout()
        form.setSpacing(6)
        form.addRow("产品型号", self.name)
        form.addRow("波长  /  nm", self.wave)
        self.fields = {}
        for k, title in zip(
            BOUNDS,
            [
                "束腰半径  /  μm",
                "测试温度  /  °C",
                "扫描步长  /  mA",
                "固化 X 预偏  /  μm",
                "固化 Y 预偏  /  μm",
                "固化温度  /  °C",
                "损耗上限  /  dB",
                "功率下限  /  mW",
                "功率上限  /  mW",
                "阈值电流上限  /  mA",
            ],
        ):
            if k == "step":
                w = Combo()
                w.addItems(["0.25", "0.5", "1.0", "2.0"])
            else:
                w = QDoubleSpinBox()
                w.setRange(*BOUNDS[k])
                w.setSingleStep(0.05)
            self.fields[k] = w
            form.addRow(title, w)
        v.addLayout(form)
        v.addWidget(
            row(
                btn("恢复已保存参数", self.load_plan),
                None,
                btn("保存并应用", self.apply, "go"),
            )
        )
        v.addStretch()
        f, v = box(pad=22, gap=12)
        h.addWidget(f, 1)
        v.addWidget(label("当前生效规格   /   边界值计入合格", "title"))
        self.limits = table(["测试项目", "下限", "上限", "单位"])
        v.addWidget(self.limits)
        t = label(
            "修改型号可另存为新产品。每次测试独立保存当时的参数。\n\n寻峰使用 1 mW 参考光。固化后以 0–40 mA 扫描，采用分段线性拟合提取阈值和斜率。DDM 为内部校准的五项仿真读数。",
            "sub",
        )
        t.setWordWrap(True)
        v.addWidget(t)
        return page

    def load_plan(self, *args):
        from .engine import METRICS, spec

        name = self.product.currentText()
        if not name:
            return
        p = self.store.plans()[name]
        self.active = p
        self.name.setText(name)
        self.wave.setCurrentText(str(p["nm"]))
        for k, w in self.fields.items():
            if k == "step":
                w.setCurrentText(str(float(p[k])))
            else:
                w.setValue(p[k])
        self.hint.setText(
            f"{p['nm']} nm    ·    {p['temp']:g} °C    ·    步长 {p['step']:g} mA"
        )
        fill(
            self.limits,
            [(METRICS[k][0], a, b, METRICS[k][1]) for k, (a, b) in spec(p).items()],
        )

    def plan(self):
        return self.active.copy()

    def apply(self):
        if self.busy():
            return
        name = self.name.text().strip()
        p = dict(
            nm=int(self.wave.currentText()),
            **{
                k: float(w.currentText()) if k == "step" else w.value()
                for k, w in self.fields.items()
            },
        )
        try:
            if not re.fullmatch(r"[\w][\w.-]{0,39}", name):
                raise ValueError("请输入有效的产品型号")
            self.store.save(name, p)
        except Exception as e:
            self.info(str(e), True)
            return
        if self.product.findText(name) < 0:
            self.product.addItem(name)
        self.product.setCurrentText(name)
        self.load_plan()
        self.clear()
        self.goto(0)
        self.info("已应用方案  " + name)

    def history(self):
        page, v = box(pad=16)
        self.query = QLineEdit()
        self.query.setPlaceholderText("搜索 SN、批次或产品型号")
        self.query.setMaximumWidth(360)
        self.query.textChanged.connect(self.refresh)
        self.total = label("", "sub")
        v.addWidget(
            row(
                label("测试记录", "title"),
                self.total,
                None,
                self.query,
                btn("载入记录", self.selected, "go"),
            )
        )
        self.hist = table(
            ["ID", "时间", "产品型号", "产品 SN", "批次", "次数", "状态", "判定说明"]
        )
        self.hist.verticalHeader().setDefaultSectionSize(33)
        self.hist.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        for i, w in enumerate([60, 175, 136, 155, 176, 65, 85]):
            self.hist.setColumnWidth(i, w)
        self.hist.horizontalHeader().setStretchLastSection(True)
        self.hist.cellDoubleClicked.connect(lambda i, j: self.selected())
        v.addWidget(self.hist, 1)
        v.addWidget(
            label(
                "双击查看曲线和原始判定。复测沿用该记录的参数快照，保留原记录。", "sub"
            )
        )
        return page

    def refresh(self):
        rows = self.store.history(self.query.text().strip())
        self.total.setText(f"{len(rows)} 条")
        fill(
            self.hist,
            [
                (
                    r["id"],
                    r["start"][:19].replace("T", " "),
                    r["product"],
                    r["sn"],
                    r["lot"],
                    r["attempt"],
                    r["status"],
                    r["reason"],
                )
                for r in rows
            ],
        )

    def selected(self):
        i = self.hist.currentRow()
        if i >= 0:
            self.recall(int(self.hist.item(i, 0).text()))

    def recall(self, i):
        if self.busy():
            return
        self.render(self.store.get(i))
        self.goto(0)

    def busy(self):
        return self.job is not None and self.job.isRunning()

    def clear(self, *args):
        self.current = None
        self.open.hide()
        self.info("待测试   ·   输入产品序列号后按回车开始")
        self.pause()
        self.slider.setRange(0, 0)
        self.slider.setEnabled(False)
        self.play.setEnabled(False)
        self.play_count.setText("— / —")
        self.outcome.setText("测试结果")
        self.outcome.setStyleSheet("color:" + INK)
        self.position.set(None)
        self.note_run.setStyleSheet("color:" + MUTED)
        self.note_run.setToolTip("")
        self.trace = []
        self.liv = []
        self.retry.setEnabled(False)
        self.output.setEnabled(False)
        self.state.setText("待测试")
        self.state.setStyleSheet("color:" + INK)
        self.progress.setValue(0)
        self.count.clear()
        self.note_run.setText("等待三轴寻峰与光电扫描")
        self.frame.setText("等待采样")
        for w in self.kpi.values():
            w.setText("—")
            w.setStyleSheet("color:" + INK)
        for t in (self.results, self.diag):
            fill(t, [])
        for n in self.notes:
            n.clear()
        self.scan_notes = ["", ""]
        self.update_scan_label()
        for c in self.curves + [self.marker, self.dots, self.envelope]:
            c.setData([], [])
        for g, x, y in zip(
            self.graphs,
            [(-12, 12), (0, 100), (0, 40), (0, 40)],
            [(-12, 12), (0, 1.1), (0, 5), (0, 1.8)],
        ):
            g.setRange(xRange=x, yRange=y, padding=0.02)

    def next_sn(self):
        self.clear()
        idx = len(self.store.history()) + 1
        while self.store.attempt(self.product.currentText(), f"DEMO-{idx:04d}") != 1:
            idx += 1
        self.sn.setText(f"DEMO-{idx:04d}")
        self.mode.setCurrentIndex(0)
        self.sn.selectAll()

    def start(self):
        if self.busy():
            return
        s = self.sn.text().strip()
        p = self.product.currentText()
        lot = self.lot.text().strip()
        if not all(re.fullmatch(r"[\w][\w.-]{0,39}", x) for x in (s, lot)):
            self.info(
                "请检查批次与 SN，限 1–40 个文字、数字、下划线、点或短横线，不能以点或短横线开头。",
                True,
            )
            return
        self.launch([(s, lot, p, self.plan(), self.mode.currentData())])

    def retest(self):
        r = self.current
        if r:
            self.sn.setText(r["sn"])
            self.lot.setText(r["lot"])
            self.product.setCurrentText(r["product"])
            self.launch(
                [(r["sn"], r["lot"], r["product"], r["plan"], self.mode.currentData())]
            )

    def generate(self):
        if self.busy():
            return
        lot = datetime.now().strftime("SIM-%m%d-%H%M%S-%f")
        self.launch(
            [
                (
                    f"{lot}-{i:02d}",
                    lot,
                    self.product.currentText(),
                    self.plan(),
                    "weak" if i == 33 else "normal",
                )
                for i in range(1, 41)
            ],
            True,
        )

    def launch(self, items, bulk=False):
        if self.busy():
            return
        self.clear()
        self.open.hide()
        for w in (self.go, self.next, self.sn, self.product, self.mode, self.lot):
            w.setEnabled(False)
        self.stop.setEnabled(True)
        if self.width() < 715 and self.show_side:
            self.show_side = False
        self.adapt()
        self.info("批量仿真中" if bulk else "正在采集   ·   点击停止可保留已采样数据")
        self.job = Job(self.store, items, bulk)
        self.pages.widget(1).setEnabled(False)
        self.generate_btn.setEnabled(False)
        self.job.update.connect(self.update_run)
        self.job.saved.connect(self.render)
        self.job.failed.connect(self.error)
        self.job.finished.connect(self.finish)
        self.job.start()

    def error(self, msg):
        self.state.setText("未保存")
        self.outcome.setText("未保存")
        self.info(msg, True)

    def finish(self):
        self.pages.widget(1).setEnabled(True)
        self.generate_btn.setEnabled(True)
        for w in (self.go, self.next, self.sn, self.product, self.mode, self.lot):
            w.setEnabled(True)
        self.stop.setEnabled(False)
        self.adapt()
        self.retry.setEnabled(self.current is not None)
        self.output.setEnabled(self.current is not None)
        if self.pages.currentIndex() == 3:
            self.show_spc()
        if self.pages.currentIndex() == 4:
            self.refresh()

    def cancel(self):
        if self.busy():
            self.job.halt.set()

    def closeEvent(self, e):
        if self.busy():
            self.cancel()
            self.info("正在停止并保存，请完成后关闭窗口。")
            e.ignore()
        else:
            e.accept()

    def update_run(self, k, v):
        if k == "stage":
            self.state.setText(v)
            self.outcome.setText(v)
            self.note_run.setText(v)
            self.info(f"{self.sn.text()}   ·   {v}   ·   停止时保留已采样数据")
        if k == "metrics":
            self.metrics(v)
        if k == "batch":
            i, n, lot = v
            self.group.setText(f"批量仿真   /   {lot}    ·    {i} / {n}")
            self.info(f"批次 {lot} 正在运行第 {i} 件，共 {n} 件")
        if k == "trace":
            self.trace.append(v)
            self.progress.setValue(min(49, len(self.trace) // 2))
            self.plot_trace()
        if k == "liv":
            self.liv.append(v)
            self.progress.setValue(50 + int(48 * v["mA"] / 40))
            self.plot_liv()

    def plot_trace(self, end=None):
        if not self.trace:
            return
        trace = self.trace[:end]
        r = trace[-1]
        self.position.set((r["x"], r["y"], r["z"]))
        x, y, p = ([v[k] for v in trace] for k in ("x", "y", "mW"))
        self.curves[0].setData(x, y)
        self.dots.setData(x, y)
        self.marker.setData(x[-1:], y[-1:])
        self.notes[0].setText(f"{r['phase']}   ·   Z {r['z']:.2f} μm")
        n = list(range(1, len(p) + 1))
        self.curves[1].setData(n, p)
        import numpy as np

        self.envelope.setData(n, np.maximum.accumulate(p))
        self.graphs[1].setXRange(0, max(50, len(self.trace)), padding=0.02)
        self.notes[1].setText(f"累计峰值  {max(p):.4f} mW")
        if self.current:
            self.play_count.setText(f"{len(p)} / {len(self.trace)}")
            if len(p) < len(self.trace):
                self.notes[0].setText(
                    f"回放   ·   {r['phase']}   ·   Z {r['z']:.2f} μm"
                )
        else:
            self.count.setText(f"{len(p)} 点")
            self.play_count.setText(f"{len(p)} 点")
            self.note_run.setText(f"{r['phase']}   ·   {p[-1]:.4f} mW")

    def update_scan_label(self):
        self.scan_value.setText(self.scan_notes[self.scan.currentIndex()])

    def plot_liv(self):
        if not self.liv:
            return
        x, p, v = ([r[k] for r in self.liv] for k in ("mA", "mW", "V"))
        self.curves[2].setData(x, p)
        self.curves[3].setData(x, v)
        self.graphs[2].setYRange(0, max(5, max(p)), padding=0.025)
        self.scan_notes[0] = f"{x[-1]:g} mA   ·   {p[-1]:.4f} mW"
        self.scan_notes[1] = f"{x[-1]:g} mA   ·   {v[-1]:.4f} V"
        self.update_scan_label()
        self.count.setText(f"{len(p)} 点")

    def metrics(self, m):
        for k, w in self.kpi.items():
            if k in m:
                w.setText(f"{m[k]:.4f}")

    def render(self, r):
        self.clear()
        self.product.setCurrentText(r["product"])
        self.current = r
        self.sn.setText(r["sn"])
        self.lot.setText(r["lot"])
        self.mode.setCurrentIndex(self.mode.findData(r["mode"]))
        self.trace = r["trace"]
        self.liv = r["liv"]
        if self.trace:
            self.slider.setRange(1, len(self.trace))
            self.slider.setValue(len(self.trace))
            self.slider.setEnabled(len(self.trace) > 1)
            self.play.setEnabled(len(self.trace) > 1)
        self.plot_liv()
        self.metrics(r["metrics"])
        self.state.setText(r["status"])
        self.state.setStyleSheet("color:" + (TEAL if r["status"] == "PASS" else RED))
        self.count.setText(f"#{r['id']}  ·  第 {r['attempt']} 次")
        self.progress.setValue(100 if r["checks"] else 0)
        self.frame.setText("A2h 96–105   " + r.get("A2_96_105", "无数据"))
        self.outcome.setText("测试结果   " + r["status"])
        self.outcome.setStyleSheet(self.state.styleSheet())
        is_ddm = any(c["result"] == "FAIL" for c in r["checks"][5:])
        self.check_tabs[int(is_ddm)].click()
        for c in r["checks"]:
            if c["key"] in self.kpi and c["result"] == "FAIL":
                self.kpi[c["key"]].setStyleSheet("color:" + RED)
        fill(
            self.results,
            [
                (
                    c["name"],
                    f"{c['value']:.4f}",
                    c["unit"],
                    f"{c['low']:g} – {c['high']:g}",
                    c["result"],
                )
                for c in r["checks"][:5]
            ],
        )
        fill(
            self.diag,
            [
                (c["name"], f"{c['value']:.4f}", c["unit"], c["result"])
                for c in r["checks"][5:]
            ],
        )
        m = r["metrics"]
        p = r["plan"]
        details = f"{r['sn']}   /   {MODES[r['mode']]}\n{r['reason']}\n{p['nm']} nm  ·  {p['temp']:g} °C  ·  {p['step']:g} mA"
        if "z" in m:
            details += f"\nXYZ  ({m['x']:g}, {m['y']:g}, {m['z']:g}) μm"
        if "dbm" in m:
            details += f"\n光功率  {m['dbm']:.3f} dBm"
        self.note_run.setText(
            r["reason"]
            + (
                f"   ·   {m['dbm']:.3f} dBm"
                if "dbm" in m and r["status"] == "PASS"
                else ""
            )
        )
        if r["status"] != "PASS":
            self.note_run.setStyleSheet("color:" + RED)
        self.note_run.setToolTip(details)
        self.info(
            (
                r["status"] + "  " + r["reason"] + "   ·   "
                if r["status"] != "PASS"
                else ""
            )
            + f"记录 #{r['id']}   ·   {r['product']}   /   {r['lot']}   /   {r['sn']}    ·    寻峰 {len(self.trace)} 点    ·    扫描 {len(self.liv)} 点    ·    "
            + ("源表已归零" if r.get("zero_verified") else "未确认归零"),
            r["status"] != "PASS",
        )
        self.output.setEnabled(True)
        self.retry.setEnabled(True)

    def write_files(self):
        if not self.current:
            return
        try:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            self.path = export(self.store, self.current)
            self.open.show()
            self.info(f"已导出 Excel、CSV 和 JSON   ·   {self.path.name}")
        except Exception as e:
            self.info(str(e), True)
        finally:
            QApplication.restoreOverrideCursor()

    def open_dir(self):
        if self.path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.path)))
