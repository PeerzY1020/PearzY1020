"""One paired trial of the Gaussian benchmark with adjustable fault injection."""

from dataclasses import asdict, replace
from datetime import datetime

from .algorithms import ALGORITHMS, run_search
from .model import AlignmentConfig, create_scenario
from .native import ROOT
from .report import write_csv, write_json
from .theme import (
    ACCENT,
    AMBER,
    MUTED,
    POSITION,
    POWER,
    STYLE,
    TRACE,
    C,
    Combo,
    G,
    W,
    button,
    chart,
    label,
    layout,
    number,
    panel,
)

FAULTS = {
    "正常工况": {},
    "无光": {"blackout": True},
    "连续中断": {"dropout_probability": 1.0},
    "间歇中断  ·  20%": {"dropout_probability": 0.20},
    "测量超时": {"sample_time_ms": 60},
    "信号漂移": {"drift_db_per_sample": 2.0},
    "采样预算不足": {"max_measurements": 5},
}
REASONS = {
    "": "通过",
    "signal_dropout": "信号中断",
    "timeout": "测量超时",
    "no_light": "无光",
    "measurement_limit": "预算耗尽",
    "signal_drift": "信号漂移",
    "convergence_loss_exceeded": "损失超标",
}


class TrialDialog(W.QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("算法仿真  /  三维高斯模型")
        self.setStyleSheet(STYLE)
        self.resize(min(1140, parent.width()), min(745, parent.height()))
        self.setMinimumSize(958, 620)
        root = layout(self, margin=12, gap=10)
        top = layout(horizontal=True, margin=(6, 4, 6, 5), gap=18)
        root.addLayout(top)
        top.addWidget(label("算法仿真", "title"))
        top.addWidget(label("三维高斯模型     /     四种算法共用初始位置和光场"))
        top.addStretch()
        top.addWidget(label("成功阈值   ≤ 0.2 dB", "success"))
        body = layout(horizontal=True, gap=10)
        root.addLayout(body, 1)
        rail = panel(body, margin=15, gap=5, name="rail")
        rail.parentWidget().setFixedWidth(212)
        rail.addWidget(label("实验条件", "section"))
        self.seed = W.QLineEdit(parent.seed.text())
        self.fault = Combo()
        self.fault.addItems(list(FAULTS))
        self.noise = number(0, 2, 0.005, parent.noise.value())
        self.backlash = number(0, 0.2, 0.001, 0.012)
        self.period = number(0.1, 100, 1, 8)
        self.step = number(0.1, 3, 0.1, 1)
        for title, obj in [
            ("工况", self.fault),
            ("随机种子", self.seed),
            ("噪声标准差  /  dB", self.noise),
            ("机械回差  /  mm", self.backlash),
            ("采样周期  /  ms", self.period),
            ("爬山步长倍率", self.step),
        ]:
            rail.addWidget(label(title, "small"))
            rail.addWidget(obj)
            obj.setAccessibleName(title)
            if obj == self.fault:
                obj.currentIndexChanged.connect(self.edited)
            elif obj == self.seed:
                obj.textChanged.connect(self.edited)
            else:
                obj.valueChanged.connect(self.edited)
        rail.addStretch()
        self.start = button("运行四种算法", self.run, "go", "play")
        self.start.setDefault(True)
        rail.addWidget(self.start)
        rail.addWidget(label("超时阈值 50 ms，掉光重试两次", "small"))
        content = layout(gap=10)
        body.addLayout(content, 1)
        tablebox = panel(content, margin=(10, 9, 10, 8), gap=6)
        title = layout(horizontal=True, margin=(5, 0, 0, 0), gap=12)
        tablebox.addLayout(title)
        title.addWidget(label("算法对比", "section"))
        self.scope = label("选择工况，运行后按行查看轨迹", "small")
        title.addWidget(self.scope, 1)
        self.open = button(
            " 打开记录", lambda: parent.reveal(self.folder), symbol="folder"
        )
        self.open.setEnabled(False)
        title.addWidget(self.open)
        self.table = W.QTableWidget(4, 7)
        self.table.setHorizontalHeaderLabels(
            [
                "算法",
                "判定",
                "采样次数",
                "失效读数",
                "限位次数",
                "损失 / dB",
                "耗时 / s",
            ]
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(W.QHeaderView.Stretch)
        header.setSectionResizeMode(0, W.QHeaderView.Fixed)
        header.resizeSection(0, 128)
        header.setSectionResizeMode(1, W.QHeaderView.Fixed)
        header.resizeSection(1, 102)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setFixedHeight(194)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(W.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(W.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(W.QAbstractItemView.SingleSelection)
        self.table.currentCellChanged.connect(self.plot)
        tablebox.addWidget(self.table)
        plotbox = panel(content, 1, margin=(10, 12, 10, 10), gap=4)
        self.current = label("有效读数与平台轨迹", "section")
        plotbox.addWidget(self.current)
        self.fig, self.canvas = chart(plotbox)
        self.note = label("", "small")
        plotbox.addWidget(self.note)
        self.state = label("", "small")
        root.addWidget(self.state)
        self.preview = True
        self.run()
        self.preview = False

    def edited(self, *_):
        timeout = self.fault.currentText() == "测量超时"
        if timeout == self.period.isEnabled():
            with C.QSignalBlocker(self.period):
                if timeout:
                    self._period = self.period.value()
                self.period.setValue(60 if timeout else self._period)
                self.period.setEnabled(not timeout)
        text = "测量超时工况固定使用 60 ms。 " if not self.period.isEnabled() else ""
        self.state.setText(text + "参数已修改，点击“运行四种算法”更新右侧结果。")

    def run(self):
        try:
            seed = int(self.seed.text())
        except ValueError:
            self.state.setText("随机种子需为整数")
            self.seed.setFocus()
            self.seed.selectAll()
            return
        fault = self.fault.currentText()
        cfg = replace(
            AlignmentConfig(
                noise_db=self.noise.value(),
                backlash_mm=self.backlash.value(),
                sample_time_ms=self.period.value(),
                step_scale=self.step.value(),
            ),
            **FAULTS[fault],
        )
        scenario = create_scenario(cfg, 0, seed)
        self.results = [run_search(cfg, key, scenario) for key in ALGORITHMS]
        self.open.setEnabled(False)
        self.scope.setText(
            f"{fault}    ·    种子 {seed}    ·    周期 {cfg.sample_time_ms:g} ms"
        )
        self.state.setText("当前为预览。运行后自动保存 JSON 和 CSV。")
        if not self.preview:
            try:
                self.folder = (
                    ROOT
                    / "outputs"
                    / "simulation"
                    / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                )
                self.folder.mkdir(parents=True)
                write_json(
                    self.folder / "trials.json",
                    self.results,
                    {"seed": seed, "config": asdict(cfg), "fault": fault},
                )
                write_csv(self.folder / "trials.csv", self.results)
                self.open.setEnabled(True)
                self.state.setText(
                    "结果已保存。选择任一算法查看读数和轨迹，耗时为模拟时间。"
                )
            except OSError as exc:
                self.state.setText(f"保存失败  {exc}")
        with C.QSignalBlocker(self.table):
            for i, r in enumerate(self.results):
                values = [
                    r.algorithm,
                    REASONS.get(r.failure_reason, r.failure_reason),
                    str(r.samples),
                    str(r.invalid_measurements),
                    str(r.limit_events),
                    f"{r.loss_db:.4f}" if r.final_power_dbm is not None else "—",
                    f"{r.time_ms / 1000:.3f}",
                ]
                for j, value in enumerate(values):
                    item = W.QTableWidgetItem(value)
                    item.setTextAlignment(C.Qt.AlignCenter)
                    if j == 1:
                        item.setForeground(G.QColor(ACCENT if r.success else AMBER))
                    if j > 1:
                        item.setFont(G.QFont("Segoe UI", 10))
                    self.table.setItem(i, j, item)
            self.table.setCurrentCell(3, 0)
        self.plot(3)

    def plot(self, index, *_):
        if index < 0 or not hasattr(self, "results"):
            return
        r = self.results[index]
        self.current.setText(
            " "
            + r.algorithm
            + "    /    "
            + REASONS.get(r.failure_reason, r.failure_reason)
        )
        self.fig.clear()
        if r.trajectory:
            power = self.fig.add_axes([0.088, 0.19, 0.48, 0.74])
            path = self.fig.add_axes([0.695, 0.19, 0.28, 0.74])
            x, y, _z, p = zip(*r.trajectory)
            power.plot(range(1, len(p) + 1), p, lw=1.1, color=POWER)
            power.set(xlabel="有效读数序号", ylabel="光功率 / dBm")
            path.plot(x, y, lw=0.9, color=TRACE, alpha=0.6)
            path.scatter(x[-1], y[-1], s=48, color=POSITION, zorder=4)
            path.set(
                xlim=(-1.6, 1.6), ylim=(-1.6, 1.6), xlabel="X / mm", ylabel="Y / mm"
            )
            path.set_aspect("equal")
            power.grid(True)
            path.grid(True)
            self.note.setText(
                " 最终位置  /  mm       "
                + "      ".join(
                    f"{k}  {v:+.4f}" for k, v in zip("XYZ", r.final_position)
                )
                + f"          峰值读数   {r.peak_measured_dbm:.4f} dBm"
            )
        else:
            self.note.setText(
                f" 无有效功率读数    ·    失效读数 {r.invalid_measurements} 次"
            )
            self.fig.text(
                0.5,
                0.56,
                REASONS.get(r.failure_reason, r.failure_reason),
                ha="center",
                color=AMBER,
                fontsize=16,
            )
            self.fig.text(0.5, 0.41, "没有可绘制的有效采样点", ha="center", color=MUTED)
        self.canvas.draw_idle()
