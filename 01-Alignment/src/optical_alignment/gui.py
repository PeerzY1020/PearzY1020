"""Zemax and LabVIEW desktop workbench."""

import csv
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

from .native import ROOT, run
from .plots import Plots
from .theme import (
    ACCENT,
    INK,
    MUTED,
    STYLE,
    C,
    Combo,
    G,
    Ruler,
    Timeline,
    W,
    button,
    icon,
    label,
    layout,
    number,
    panel,
    rule,
)


class Job(C.QThread):
    data = C.Signal(str, object)

    def __init__(self, seed, noise, model, scan):
        super().__init__()
        self.args = seed, noise, model, scan

    def emit_update(self, tag, payload):
        if self.isInterruptionRequested() and tag != "done":
            raise InterruptedError("已停止，保留已写入的数据")
        self.data.emit(tag, payload)

    def run(self):
        seed, noise, model, scan = self.args
        try:
            run(seed, self.emit_update, noise=noise, model=model, scan=scan)
        except Exception as exc:  # noqa: BLE001 - propagate worker errors to the GUI thread
            self.data.emit("error", str(exc))


class Bench(W.QMainWindow, Plots):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("光纤自动耦合与光功率闭环控制系统")
        self.setWindowIcon(icon("pulse", ACCENT))
        self.setStyleSheet(STYLE)
        self.resize(1280, 800)
        self.setMinimumSize(1010, 640)
        self.dest = ROOT / "outputs"
        self.job = self.grid = self.result = None
        self.rows = []
        self.index = 0
        self.timer = C.QTimer(self, interval=115)
        self.timer.timeout.connect(self.advance)
        root = W.QWidget(objectName="root")
        self.setCentralWidget(root)
        base = layout(root)
        bar = panel(base, horizontal=True, margin=(16, 12, 16, 12), gap=8, name="bar")
        bar.addWidget(label("光纤自动耦合", "title"))
        bar.addStretch()
        self.sim = button(" 算法仿真", self.simulate, symbol="trial")
        bar.addWidget(self.sim)
        bar.addWidget(button(" 基准报告", self.report, symbol="report"))
        self.directory = button(" 数据目录", self.open_dir, symbol="folder")
        bar.addWidget(self.directory)
        bar.addSpacing(6)
        self.history = Combo()
        self.history.setFixedWidth(257)
        self.history.setAccessibleName("历史记录")
        self.history.setToolTip(
            "选择已保存的联调记录。扫图记录可查看热力图和三维曲面。"
        )
        self.history.setPlaceholderText("历史记录")
        bar.addWidget(self.history)
        body = layout(horizontal=True, margin=(0, 0, 9, 0), gap=8)
        base.addLayout(body, 1)
        rail = panel(body, margin=(16, 16, 16, 16), gap=7, name="rail")
        self.rail = rail.parentWidget()
        self.controls(rail)
        area = layout(gap=6)
        body.addLayout(area, 1)
        self.metrics = []
        self.names = []
        band = panel(area, horizontal=True, margin=(16, 16, 16, 12), gap=16, name="readings")
        for i, title in enumerate(["耦合效率", "回位功率", "耦合损失", "寻峰耗时"]):
            if i:
                rule(band, vertical=True)
            col = layout(gap=4)
            band.addLayout(col, 12 if i == 0 else 10)
            self.names.append(label(title))
            self.metrics.append(label("—", "num"))
            col.addWidget(self.names[-1])
            col.addWidget(self.metrics[-1])
        self.build_plots(area)
        foot = panel(
            base, horizontal=True, margin=(16, 8, 16, 8), gap=16, name="footer"
        )
        self.heading = label("待机", "success")
        self.phase = label("选择参数后开始联调", "small")
        self.phase.setTextFormat(C.Qt.PlainText)
        self.phase.setMinimumWidth(0)
        self.phase.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Preferred)
        self.caption = label("", "small")
        for item, weight in [(self.heading, 0), (self.phase, 1), (self.caption, 0)]:
            foot.addWidget(item, weight)
        self.history.currentIndexChanged.connect(self.load_record)
        self.busy(False)
        self.refresh()
        for key, cb in [
            ("F5", self.start),
            ("Esc", self.cancel),
            ("Ctrl+Space", self.toggle),
        ]:
            G.QShortcut(G.QKeySequence(key), self, activated=cb)

    def controls(self, rail):
        rail.addWidget(label("联调参数", "section"))
        rail.addWidget(label("Zemax + LabVIEW   1550 nm / 1 mW", "small"))
        rail.addSpacing(4)
        self.model = Combo()
        self.model.addItem("POP   ·   N-BK7 非球面", "pop")
        self.model.addItem("FICL   ·   近轴透镜", "ficl")
        self.model.setToolTip("POP 采用物理光学传播，FICL 采用近轴耦合模型")
        self.seed = W.QLineEdit("20261224")
        self.noise = number(0, 2, 0.005, 0.02)
        for title, obj in [
            ("光学模型", self.model),
            ("随机种子", self.seed),
            ("噪声标准差  /  dB", self.noise),
        ]:
            obj.setAccessibleName(title)
            rail.addWidget(label(title, "small"))
            rail.addWidget(obj)
        self.scan = W.QCheckBox("扫描最终 Z 平面")
        self.scan.setChecked(True)
        self.scan.setToolTip(
            "寻峰后另扫 25 × 25 点，生成热力图和三维曲面。扫图耗时不计入寻峰。"
        )
        rail.addWidget(self.scan)
        rail.addSpacing(3)
        buttons = layout(horizontal=True, gap=8)
        rail.addLayout(buttons)
        self.go = button(" 开始联调", self.start, "go", "play")
        self.go.setToolTip("开始联调  F5")
        self.stop = button("停止", self.cancel, "stop")
        self.stop.setToolTip("停止联调  Esc")
        buttons.addWidget(self.go, 1)
        buttons.addWidget(self.stop)
        self.progress = W.QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 138)
        rail.addWidget(self.progress)
        rail.addSpacing(12)
        rule(rail)
        rail.addSpacing(8)
        coord = layout(horizontal=True)
        rail.addLayout(coord)
        self.xyztitle = label("平台位置", "section")
        coord.addWidget(self.xyztitle)
        coord.addStretch()
        coord.addWidget(label("µm"))
        self.coords = []
        for axis, limit in zip("XYZ", (12, 12, 120)):
            row = layout(horizontal=True, gap=12)
            rail.addLayout(row)
            row.addWidget(label(axis, "num"))
            ruler = Ruler()
            ruler.setToolTip(f"{axis} 轴行程 ±{limit} µm")
            row.addWidget(ruler, 1)
            value = label("—", "num")
            value.setAlignment(C.Qt.AlignRight | C.Qt.AlignVCenter)
            value.setFixedWidth(82)
            row.addWidget(value)
            self.coords.append((ruler, value, limit))
        rail.addStretch(1)
        self.counts = label("", "small")
        rail.addWidget(self.counts)

    def transport(self, box):
        row = layout(horizontal=True, margin=(12, 0, 12, 4), gap=12)
        box.addLayout(row)
        self.play = button(" 播放", self.toggle, "tab", "play")
        self.play.setFixedWidth(84)
        self.play.setToolTip("播放或暂停  Ctrl + 空格")
        self.slider = Timeline(C.Qt.Horizontal)
        self.slider.setAccessibleName("采样序号")
        self.slider.setRange(1, 113)
        self.slider.valueChanged.connect(self.scrub)
        self.slider.sliderPressed.connect(self.pause)
        self.counter = label("—", "num")
        self.counter.setFixedWidth(90)
        self.counter.setAlignment(C.Qt.AlignCenter)
        row.addWidget(self.play)
        row.addWidget(self.slider, 1)
        row.addWidget(self.counter)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.rail.setFixedWidth(254 if self.width() < 1150 else 268)
        self.rail.layout().setSpacing(4 if self.height() < 730 else 8)
        if self.rows:
            self.readouts()

    def simulate(self):
        from .simulation import TrialDialog

        self.pause()
        TrialDialog(self).exec()
        self.sim.setFocus()

    def reveal(self, path):
        try:
            os.startfile(path)
        except OSError as exc:
            W.QMessageBox.warning(self, "无法打开文件或目录", str(exc))

    def report(self):
        self.reveal(ROOT / "outputs" / "verified_1000" / "benchmark_report.html")

    def open_dir(self):
        self.reveal(self.dest)

    def refresh(self):
        with C.QSignalBlocker(self.history):
            self.history.clear()
            records = [
                f.parent
                for folder in ("pop", "joint")
                for f in (ROOT / "outputs" / folder).glob("*/result.json")
                if (f.parent / "trace.csv").is_file()
            ]
            records.sort(key=lambda p: p.name, reverse=True)
            for path in records:
                s = path.name
                model = "POP" if path.parent.name == "pop" else "FICL"
                detail = "扫图" if (path / "map.csv").exists() else "拟合"
                self.history.addItem(
                    icon("history"),
                    f" {model}   {s[4:6]}/{s[6:8]}  {s[9:11]}:{s[11:13]}:{s[13:15]}   {detail}",
                    path,
                )
            if records:
                default = next(
                    (p for p in records if (p / "map.csv").exists()), records[0]
                )
                self.history.setCurrentIndex(
                    records.index(self.dest if self.dest in records else default)
                )
        if records:
            self.load_record()
        else:
            self.blank()

    def blank(self):
        self.rows = []
        self.index = 0
        self.result = self.grid = None
        self.play.setEnabled(False)
        self.slider.setEnabled(False)
        self.counter.setText("—")
        self.caption.clear()
        self.counts.setText("0 个位置      0 次读数")
        self.progress.setValue(0)
        self.slider.setValue(1)
        for obj in self.metrics:
            obj.setText("—")
        for ruler, value, _ in self.coords:
            value.setText("—")
            ruler.value = None
            ruler.update()
        self.axes()

    def status(self, title, detail, kind="success"):
        self.heading.setText(title)
        self.heading.setObjectName(kind)
        self.heading.style().polish(self.heading)
        self.phase.setText(detail)
        self.phase.setToolTip(detail)

    def load_record(self):
        path = self.history.currentData()
        if not path:
            return
        self.pause()
        self.dest = Path(path)
        try:
            result = json.loads((self.dest / "result.json").read_text(encoding="utf8"))
            model = result.get("model", "ficl")
            with (self.dest / "trace.csv").open(encoding="utf-8-sig") as f:
                rows = [
                    tuple(
                        float(r[k]) for k in ("x_um", "y_um", "z_um", "lv_dbm", model)
                    )
                    for r in csv.DictReader(f)
                ]
            if (
                len(rows) != result["positions"]
                or not rows
                or not np.isfinite(rows).all()
            ):
                raise ValueError("采样记录不完整")
            self.model.setCurrentIndex(self.model.findData(model))
            self.seed.setText(str(result["seed"]))
            self.noise.setValue(result["noise_db"])
            self.rows, self.result = rows, result
            self.index = len(rows)
            self.grid = None
            detail = "未扫图"
            if (self.dest / "map.csv").is_file():
                try:
                    raw = np.loadtxt(self.dest / "map.csv", delimiter=",", skiprows=1)
                    if raw.shape != (625, 4) or not np.isfinite(raw).all():
                        raise ValueError
                    grid = raw[np.lexsort((raw[:, 0], raw[:, 1]))]
                    if not np.array_equal(
                        grid[:, :2],
                        np.array(
                            [(x, y) for y in range(-12, 13) for x in range(-12, 13)]
                        ),
                    ):
                        raise ValueError
                    self.grid = grid[:, 3].reshape(25, 25)
                    detail = "最终 Z 平面 625 点"
                except (ValueError, OSError):
                    detail = "扫图数据不完整，已切换至 Z 轴"
            self.scan.setChecked(self.grid is not None)
            self.progress.setValue(138)
            with C.QSignalBlocker(self.slider):
                self.slider.setRange(1, self.index)
                self.slider.setValue(self.index)
            self.play.setEnabled(True)
            self.slider.setEnabled(True)
            ok = -10 * np.log10(max(rows[-1][4], 1e-15)) <= 0.2
            self.status(
                "回位达标" if ok else "回位未达标",
                f"历史回放    {model.upper()}    ·    {detail}    ·    回位损失限值 0.2 dB",
                "success" if ok else "failure",
            )
            self.metrics[0].setToolTip(
                "光学模型给出的效率。功率读数另加噪声，可能略高于 0 dBm。"
            )
            self.metrics[2].setToolTip(
                f"按 100% 耦合计算损失。与同轴参考的回位差值为 {result['loss_db']:+.6f} dB"
            )
            self.axes()
            self.readouts()
            self.lineplot()
        except (OSError, KeyError, ValueError, TypeError) as exc:
            self.blank()
            self.status("记录无法读取", str(exc), "failure")

    def readouts(self):
        x, y, z, p, eta = self.rows[self.index - 1]
        final = self.result and self.index == len(self.rows)
        self.names[1].setText("回位功率" if final else "采样功率")
        self.names[3].setText("全程寻峰耗时" if self.result else "运行时间")
        duration = (
            self.result["seconds"]
            if self.result
            else (
                self.elapsed
                if self.elapsed is not None
                else time.monotonic() - self.begin
            )
        )
        vals = [
            (f"{eta * 100:.4f}", "%"),
            (f"{p:.4f}", "dBm"),
            (f"{-10 * np.log10(max(eta, 1e-15)):.5f}", "dB"),
            (f"{duration:.2f}", "s"),
        ]
        for i, (obj, (val, unit)) in enumerate(zip(self.metrics, vals)):
            size = (
                (30 if i == 0 else 26)
                if self.width() >= 1150
                else (23 if i == 0 else 21)
            )
            obj.setText(
                f'<span style="font-size:{size}px;font-weight:600;color:{ACCENT if i == 0 else INK}">{val}</span> <span style="font-size:13px;color:{MUTED}">{unit}</span>'
            )
        for (ruler, value, limit), v in zip(self.coords, (x, y, z)):
            ruler.value = v / limit
            ruler.update()
            value.setText(f"{v:+.3f}")
        self.counter.setText(
            f"{self.index:03d} / {len(self.rows) if self.result else 113}"
        )
        self.counts.setText(
            f"共 {len(self.rows)} 个位置      {len(self.rows) * 3} 次读数"
        )
        self.caption.setText(
            f"采样序号  {self.index}     ·     "
            + (
                "初始测量"
                if self.index == 1
                else "网格捕获"
                if self.index <= 76
                else "逐轴精调"
                if self.index < 113
                else "回位验证"
            )
        )

    def scrub(self, index):
        if self.result and 1 <= index <= len(self.rows):
            self.index = index
            self.readouts()
            self.position()

    def advance(self):
        if self.index >= len(self.rows):
            self.pause()
        else:
            self.slider.setValue(self.index + 1)

    def pause(self):
        self.timer.stop()
        self.play.setText(" 播放")
        self.play.setIcon(icon("play", ACCENT))

    def toggle(self):
        if not self.play.isEnabled():
            return
        if self.timer.isActive():
            self.pause()
        else:
            if self.index == len(self.rows):
                self.slider.setValue(1)
            self.play.setText(" 暂停")
            self.play.setIcon(icon("pause", ACCENT))
            self.timer.start()

    def busy(self, flag):
        self.progress.setVisible(flag)
        self.stop.setEnabled(flag)
        for obj in self.history, self.go, self.seed, self.noise, self.model, self.scan:
            obj.setEnabled(not flag)

    def start(self):
        if not self.go.isEnabled():
            return
        try:
            seed = int(self.seed.text())
        except ValueError:
            self.pause()
            self.status("参数错误", "随机种子需为整数", "failure")
            self.seed.setFocus()
            self.seed.selectAll()
            return
        self.pause()
        self.busy(True)
        self.history.setCurrentIndex(-1)
        self.directory.setEnabled(False)
        self.blank()
        self.names[1].setText("采样功率")
        self.metrics[2].setToolTip("按 100% 耦合计算损失")
        self.status("联调中", "正在启动")
        self.elapsed = None
        self.begin = time.monotonic()
        self.last = 0
        self.job = Job(
            seed, self.noise.value(), self.model.currentData(), self.scan.isChecked()
        )
        self.job.data.connect(self.update_job)
        self.job.finished.connect(self.finished)
        self.job.start()

    def finished(self):
        self.busy(False)
        self.directory.setEnabled(True)

    def cancel(self):
        if self.job and self.job.isRunning():
            self.stop.setEnabled(False)
            self.job.requestInterruption()
            self.status("正在停止", "等待本次反馈返回", "warning")

    @C.Slot(str, object)
    def update_job(self, tag, value):
        if tag == "status":
            self.status("联调中", value)
        elif tag == "sample":
            self.rows.append((*value[2:5], value[6], value[5]))
            self.index = len(self.rows)
            self.readouts()
            self.progress.setValue(self.index)
            self.slider.setValue(self.index)
            self.status(
                "联调中", "网格捕获" if self.index <= 76 else "LabVIEW 拟合与回位"
            )
            if time.monotonic() - self.last > 0.16 or self.index == 113:
                self.lineplot()
                self.last = time.monotonic()
        elif tag == "map":
            self.progress.setValue(113 + value)
            self.status("扫描中", f"Zemax 最终 Z 平面    {25 * value} / 625 点")
        elif tag == "done":
            self.refresh()
            self.phase.setText(self.phase.text().replace("历史回放", "联调完成"))
        elif tag == "error":
            self.elapsed = time.monotonic() - self.begin
            if self.rows:
                self.lineplot()
            self.status(
                "联调已停止" if self.job.isInterruptionRequested() else "联调失败",
                value,
                "failure",
            )
        elif tag == "path":
            self.dest = value
            self.directory.setEnabled(True)

    def closeEvent(self, event):
        self.pause()
        if self.job and self.job.isRunning():
            self.cancel()
            event.ignore()
            self.job.finished.connect(self.close)
        else:
            event.accept()


def launch_gui():
    app = W.QApplication.instance() or W.QApplication(sys.argv)
    gui = Bench()
    screen = app.primaryScreen().availableGeometry()
    gui.resize(min(1280, screen.width() - 28), min(800, screen.height() - 54))
    gui.show()
    app.exec()
