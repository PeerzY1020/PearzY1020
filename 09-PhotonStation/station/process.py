import csv
import math
from itertools import groupby
from pathlib import Path

import pyqtgraph as pg
from PySide6.QtWidgets import QGridLayout

from .analysis import design
from .physics import overlap, tolerance
from .theme import AMBER, BLUE, MUTED, RED, TEAL
from .widgets import box, btn, fill, graph, label, line, table


class Process:
    def make_spc(self):
        page, l = box(style="canvas", pad=12, gap=6)
        top, h = box(True)
        self.group = label("选择批次", "title")
        h.addWidget(self.group)
        h.addStretch()
        self.generate_btn = btn("生成 40 件演示批次", self.generate, "go")
        h.addWidget(self.generate_btn)
        h.addWidget(btn("停止批次", self.cancel))
        self.cap = label()
        self.cap.setWordWrap(True)
        l.addWidget(top)
        l.addWidget(self.cap)
        f, self.ig, self.ic, self.ih = graph(
            "单值控制图  I", "首测序号", "光功率 / mW", TEAL
        )
        l.addWidget(f, 3)
        f, self.mg, self.mc, self.mh = graph(
            "移动极差  MR", "首测序号", "极差 / mW", BLUE
        )
        l.addWidget(f, 2)
        bottom, v = box(pad=10)
        v.addWidget(label("异常定位    ·    双击查看原记录", "title"))
        self.alert = table(["序号", "记录 ID", "产品 SN", "功率 / mW", "信号", "规格"])
        self.alert.horizontalHeader().setSectionResizeMode(
            2, self.alert.horizontalHeader().ResizeMode.ResizeToContents
        )
        self.alert.cellDoubleClicked.connect(
            lambda i, j: self.recall(int(self.alert.item(i, 1).text()))
        )
        v.addWidget(self.alert)
        l.addWidget(bottom, 2)
        return page

    def show_spc(self):
        r = self.current
        self.ig.clear()
        self.mg.clear()
        self.ih.clear()
        self.mh.clear()
        fill(self.alert, [])
        if not r:
            self.group.setText("过程监控   /   暂无批次")
            self.cap.setText(
                "可生成 40 件独立仿真样品。第 33 件注入发光效率下降，用于验证报警与追溯。"
            )
            return
        d = self.store.cohort(r)
        self.group.setText(f"{r['product']}   /   {r['lot']}   ·   同方案有效首测")
        if not d:
            self.cap.setText("无有效首测。中断、仪器错误及复测不进入统计。")
            return
        x, m = d["values"], d["mr"]
        n = len(x)
        for g, a, b, c in [(self.ig, x, 1, TEAL), (self.mg, m, 2, BLUE)]:
            g.plot(
                list(range(b, n + 1)),
                a,
                pen=pg.mkPen(c, width=2),
                symbol="o",
                symbolSize=6,
                symbolBrush=c,
                symbolPen=None,
            )
            g.enableAutoRange()
        self.ih.setText(
            f"规格 {d['low']:.2f} – {d['high']:.2f} mW   ·   橙色虚线为控制限"
        )
        msg = f"有效首测 {n} 件    ·    整机合格 {d['passed']} 件    ·    合格率 {100 * d['passed'] / n:.1f}%"
        if "cpk" not in d:
            self.cap.setText(
                msg + "    ·    需要至少 20 件且基准移动极差非零，才计算控制限。"
            )
            return
        for g, ks in [
            (self.ig, ["center", "ucl", "lcl"]),
            (self.mg, ["meanrange", "mr_limit"]),
        ]:
            for j, k in enumerate(ks):
                line(g, d[k], AMBER if j else MUTED)
        self.mh.setText(
            f"MR 上限 {d['mr_limit']:.3f} mW    ·    σ = {d['sigma']:.4f} mW"
        )
        events = sorted(set(d["flags"] + d["jumps"]))
        if not d.get("baseline_stable", True) or d.get("cpk") is None:
            cap_text = "    ·    建限期失控，暂停计算 Cp / Cpk"
        elif events:
            cap_text = f"    ·    过程存在 {len(events)} 处失控信号，暂停报告量产能力（前 20 件基准参考 Cpk {d['cpk']:.2f}）"
        else:
            cap_text = f"    ·    前 20 件基准  Cp {d['cp']:.2f}    Cpk {d['cpk']:.2f}    ·    未发现单点越界"
        self.cap.setText(msg + cap_text)
        for g, vals, flags, offset in [
            (self.ig, x, d["flags"], 0),
            (self.mg, m, d["jumps"], 1),
        ]:
            g.plot(
                [i + 1 for i in flags],
                [vals[i - offset] for i in flags],
                pen=None,
                symbol="o",
                symbolBrush=RED,
                symbolPen="w",
                symbolSize=10,
            )
        fill(
            self.alert,
            [
                (
                    i + 1,
                    d["ids"][i],
                    d["sn"][i],
                    f"{x[i]:.4f}",
                    " + ".join(
                        t for t, k in [("I", "flags"), ("MR", "jumps")] if i in d[k]
                    ),
                    "功率超限" if not d["low"] <= x[i] <= d["high"] else "功率合格",
                )
                for i in events
            ],
        )

    def make_doe(self):
        page, l = box(style="canvas", pad=12, gap=6)
        self.dtitle = label("", "title")
        self.dinfo = label()
        self.dinfo.setWordWrap(True)
        f, v = box()
        v.addWidget(self.dtitle)
        v.addWidget(self.dinfo)
        l.addWidget(f)
        g = QGridLayout()
        f, self.tplot, _, self.thint = graph("单轴装配公差（按允许预算归一化）", "归一化偏移  δ / δ_budget", "损耗 / dB")
        g.addWidget(f, 0, 0)
        f, self.eplot, _, self.ehint = graph(
            "DOE 主效应与交互效应", "因子组合", "高低水平均值差 / dB"
        )
        g.addWidget(f, 0, 1)
        f, v = box()
        v.addWidget(label("2³ 全因子试验   ·   每组 4 次，随机顺序", "title"))
        self.dtable = table(["序号", "X / μm", "固化 / °C", "Y / μm", "损耗 / dB"])
        v.addWidget(self.dtable)
        g.addWidget(f, 1, 0)
        f, v = box()
        self.best = label("", "title")
        self.note = label("", "sub")
        self.note.setWordWrap(True)
        from .widgets import row

        v.addWidget(row(self.best, None, btn("填入方案草稿", self.transfer)))
        v.addWidget(self.note)
        self.groups = table(["X / μm", "固化 / °C", "Y / μm", "均值 / dB", "合格数"])
        v.addWidget(self.groups)
        g.addWidget(f, 1, 1)
        g.setRowStretch(0, 5)
        g.setRowStretch(1, 4)
        l.addLayout(g, 1)
        return page

    def transfer(self):
        if self.busy():
            return
        self.load_plan()
        for k, val in zip(("offset", "cure", "yoff"), self.suggestion):
            self.fields[k].setValue(float(val))
        self.goto(1)
        self.info(
            "已填入仿真候选组合。确认后点保存并应用，再用同一 SN 开始测试。复测按钮保留原记录参数。"
        )

    def show_doe(self):
        p = self.plan()
        w, nm, limit = p["w"], p["nm"], p["loss"]
        dx, dz = tolerance(w, nm, limit)
        self.dtitle.setText(
            f"公差与工艺实验    /    {self.product.currentText()}     ·     {nm} nm     ·     束腰半径 {w:.2f} μm"
        )
        self.dinfo.setText(
            f"在 {limit:.2f} dB 损耗预算下，横向单轴允许 ±{dx:.3f} μm，轴向允许 ±{dz:.2f} μm。    A 为 X 预偏，B 为固化温度，C 为 Y 预偏。"
        )
        self.tplot.clear()
        self.eplot.clear()
        self.thint.setText(f"横轴 1.0 = 横向 ±{dx:.2f} μm（蓝）/ 轴向 ±{dz:.1f} μm（绿）")
        for j, t, color in [(0, dx, BLUE), (2, dz, TEAL)]:
            u = [i / 50 for i in range(-75, 76)]
            self.tplot.plot(
                u,
                [
                    -10
                    * math.log10(max(overlap([v * t if k == j else 0 for k in range(3)], w, nm), 1e-12))
                    for v in u
                ],
                pen=pg.mkPen(color, width=2.4),
            )
        line(self.tplot, limit, AMBER)
        if nm == 1550 and w == 5.2:
            with (
                Path(__file__).with_name("zemax_pop.csv").open(encoding="utf-8") as file
            ):
                for r in csv.DictReader(file):
                    if r["case"] in ("X1", "X2", "Z-20", "Z20", "Z-50", "Z50"):
                        ux = float(r["X_um"]) / dx if float(r["X_um"]) else float(r["Z_um"]) / dz
                        self.tplot.plot(
                            [ux],
                            [-10 * math.log10(max(float(r["receiver"]), 1e-12))],
                            pen=None,
                            symbol="d",
                            symbolBrush=AMBER,
                            symbolPen="w",
                        )
            self.thint.setText(f"1.0 = 横向 ±{dx:.2f} μm（蓝）/ 轴向 ±{dz:.1f} μm（绿）· POP 橙菱形")
        rows, effects = design(p)
        self.eplot.getAxis("bottom").setTicks([list(enumerate(effects))])
        self.eplot.addItem(
            pg.BarGraphItem(
                x=list(range(7)),
                height=list(effects.values()),
                width=0.58,
                brushes=[BLUE if v > 0 else TEAL for v in effects.values()],
                pen=None,
            )
        )
        self.ehint.setText(
            "绝对效应最大   " + max(effects, key=lambda k: abs(effects[k]))
        )
        self.tplot.enableAutoRange()
        self.eplot.enableAutoRange()
        fill(
            self.dtable,
            [
                (
                    r["n"],
                    f"{r['x_um']:.2f}",
                    r["cure_C"],
                    r["y_um"],
                    f"{r['loss_dB']:.5f}",
                )
                for r in rows
            ],
        )

        def group(r):
            return r["x_um"], r["cure_C"], r["y_um"]

        summary = []
        for (x, t, y), rs in groupby(sorted(rows, key=group), key=group):
            losses = [r["loss_dB"] for r in rs]
            summary.append(
                (
                    f"{x:.2f}",
                    t,
                    y,
                    f"{sum(losses) / 4:.5f}",
                    f"{sum(v <= limit for v in losses)} / 4",
                )
            )
        summary.sort(key=lambda r: float(r[3]))
        self.suggestion = summary[0][:3]
        fill(self.groups, summary)
        self.best.setText("各组合平均损耗   ·   最低 " + summary[0][3] + " dB")
        self.note.setText(
            "固化位移采用假设模型，结果仅用于比较本次仿真组合。试验独立于工位批次。"
        )
