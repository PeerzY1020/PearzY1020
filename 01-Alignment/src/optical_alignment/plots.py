"""Plots share one sample cursor. Spatial maps always describe the final Z plane."""

import numpy as np
from matplotlib.ticker import MaxNLocator
from scipy.interpolate import RegularGridInterpolator

from .theme import (
    FIELD,
    FIT_Z,
    INK,
    MUTED,
    PANEL,
    PEAK,
    POSITION,
    POWER,
    TRACE,
    W,
    button,
    chart,
    label,
    layout,
    panel,
)


class Plots:
    def build_plots(self, area):
        top = layout(horizontal=True, gap=10)
        area.addLayout(top, 59)
        self.heat = None
        self.graphs = {}
        self.tabs = {}
        for key, title, choices in [
            ("field", "耦合分布", ["热力图", "曲面", "Z 轴"]),
            ("path", "平台运动", ["XY 轨迹", "精调拟合"]),
            ("power", "光功率", []),
        ]:
            box = panel(
                top if choices else area, 1 if choices else 41, margin=(5, 6, 5, 6)
            )
            head = layout(horizontal=True, margin=(11, 5, 10, 3), gap=4)
            box.addLayout(head)
            head.addWidget(
                label(title + "  /  dBm" if key == "power" else title, "section")
            )
            head.addStretch()
            for i, name in enumerate(choices):
                b = button(
                    name, lambda checked=False, k=key, j=i: self.view(k, j), "tab"
                )
                b.setCheckable(True)
                head.addWidget(b)
                self.tabs[key, i] = b
            if not choices:
                for name, color in [("三次均值", POWER), ("累计峰值", PEAK)]:
                    head.addWidget(
                        label(
                            f'<span style="color:{color}">━</span>  {name}　', "small"
                        )
                    )
                self.peak = label("", "num")
                head.addWidget(self.peak)
            self.graphs[key] = chart(box)
            if key == "power":
                self.transport(box)
        self.fig, self.canvas = self.graphs["power"]
        self.canvas.mpl_connect("button_press_event", self.pick)
        self.graphs["field"][1].mpl_connect("motion_notify_event", self.probe)

    def pick(self, event):
        if (
            event.inaxes == self.power
            and event.xdata is not None
            and self.slider.isEnabled()
        ):
            self.pause()
            self.slider.setValue(round(event.xdata))

    def probe(self, event):
        if (
            self.grid is None
            or self.heat is None
            or event.inaxes != self.heat
            or event.xdata is None
        ):
            return
        x, y = (int(np.clip(round(t), -12, 12)) for t in (event.xdata, event.ydata))
        eta = self.grid[y + 12, x + 12]
        W.QToolTip.showText(
            event.guiEvent.globalPosition().toPoint(),
            f"X {x:+d} µm    Y {y:+d} µm\n{10 * np.log10(max(eta, 1e-15)):.4f} dBm    {eta * 100:.4f} %",
            self.graphs["field"][1],
        )

    def axes(self):
        self.lines = {}
        self.fig.clear()
        self.power = ax = self.fig.add_axes([0.079, 0.18, 0.895, 0.68])
        ax.grid(True)
        ax.set(
            xlim=(1, 113), ylim=(-50, 3), xticks=[1, 15, 30, 45, 60, 76, 90, 100, 113]
        )
        ax.yaxis.set_major_locator(MaxNLocator(5))
        ax.axvspan(76.5, 113, color=POWER, alpha=0.022)
        ax.axvline(76.5, ls="--", color="#a6b6b9", lw=0.8)
        ax.text(
            0.01, 1.045, "网格捕获", transform=ax.transAxes, color=MUTED, fontsize=8
        )
        ax.text(
            0.69,
            1.045,
            "逐轴精调与回位",
            transform=ax.transAxes,
            color=MUTED,
            fontsize=8,
        )
        (self.line,) = ax.plot([], [], color=POWER, lw=1.5)
        (self.best,) = ax.plot([], [], color=PEAK, lw=1.5)
        self.cursor = ax.axvline(1, color=INK, alpha=0.55, lw=0.9, visible=False)
        (self.pin,) = ax.plot(
            [], [], "o", mec=PANEL, mew=1.3, ms=8, color=POWER, clip_on=False
        )
        self.peak.setText("— dBm")
        self.view("path", 0 if self.grid is not None or not self.result else 1)
        self.view("field", 0 if self.grid is not None else 2)
        self.canvas.draw_idle()

    def view(self, key, i):
        fig, canvas = self.graphs[key]
        fig.clear()
        for (k, j), b in self.tabs.items():
            if k == key:
                b.setChecked(i == j)
                available = (
                    (self.grid is not None or j == 2)
                    if k == "field"
                    else (j == 0 or bool(self.result and self.result.get("fits")))
                )
                b.setEnabled(available)
                b.setToolTip(
                    ""
                    if available
                    else "需要扫描最终 Z 平面"
                    if key == "field"
                    else "寻峰完成后可用"
                )
        self.lines.pop(key, None)
        if key == "field":
            self.heat = None
            if i == 0:
                self.map_image(fig)
            elif i == 1:
                self.surface_plot(fig)
            else:
                self.zplot = fig.add_axes([0.18, 0.21, 0.76, 0.71])
                self.zplot.set(
                    xlim=(1, 113),
                    ylim=(-125, 125),
                    ylabel="Z / µm",
                    xlabel="采样序号",
                    xticks=[1, 20, 40, 60, 80, 100, 113],
                    yticks=[-120, -60, 0, 60, 120],
                )
                self.zplot.grid(True)
                self.new_line(key, self.zplot, POWER)
        elif i == 0:
            self.track = ax = fig.add_axes([0.14, 0.19, 0.80, 0.75])
            ax.set(
                xlim=(-13, 13),
                ylim=(-13, 13),
                xlabel="X / µm",
                ylabel="Y / µm",
                xticks=range(-12, 13, 4),
                yticks=range(-12, 13, 4),
            )
            ax.set_aspect("equal", adjustable="box")
            ax.grid(True)
            self.new_line(key, ax, TRACE)
        else:
            self.fit_plots(fig)
        self.update_path()
        canvas.draw_idle()

    def new_line(self, key, ax, color):
        (line,) = ax.plot(
            [],
            [],
            lw=0.9 if key == "path" else 1.2,
            color=color,
            alpha=0.6 if key == "path" else 1,
            marker="." if key == "path" else None,
            ms=4,
        )
        (dot,) = ax.plot(
            [],
            [],
            "o",
            color=POSITION if key == "path" else INK,
            ms=8,
            mec=PANEL,
            mew=1.5,
            clip_on=False,
        )
        self.lines[key] = (line, dot)

    def update_path(self):
        if not self.rows:
            return
        x, y, z, _p, _ = np.asarray(self.rows[: self.index]).T
        for key, (line, dot) in self.lines.items():
            a, b = (x, y) if key == "path" else (np.arange(1, len(z) + 1), z)
            line.set_data(a, b)
            dot.set_data(a[-1:], b[-1:])
            self.graphs[key][1].draw_idle()

    def lineplot(self):
        p = np.asarray(self.rows)[:, 3]
        n = np.arange(1, len(p) + 1)
        self.line.set_data(n, p)
        self.best.set_data(n, np.maximum.accumulate(p))
        self.power.set_ylim(
            min(-5, p.min() * 1.08 - 1), max(1, p.max() + 1, -p.min() * 0.08)
        )
        self.position()

    def position(self):
        p = self.rows[self.index - 1][3]
        self.cursor.set_xdata([self.index] * 2)
        self.cursor.set_visible(True)
        self.pin.set_data([self.index], [p])
        self.peak.setText(f"{max(row[3] for row in self.rows[: self.index]):.4f} dBm")
        self.update_path()
        self.canvas.draw_idle()

    def fit_plots(self, fig):
        self.fit_axis = ax = fig.add_axes([0.165, 0.20, 0.78, 0.73])
        xx = np.linspace(-2, 2, 101)
        for rec, color in zip(self.result["fits"][-3:], (POWER, PEAK, FIT_Z)):
            ax.scatter(range(-2, 3), rec["dbm"], color=color, s=21, zorder=5)
            ax.plot(
                xx,
                np.polynomial.polynomial.polyval(xx, rec["coefficients"]),
                label=rec["axis"],
                color=color,
            )
        ax.set(xlabel="相对步数", ylabel="功率 / dBm", xticks=range(-2, 3))
        ax.grid(True)
        ax.legend(loc="lower center", ncol=3, fontsize=8)

    def mesh(self):
        t = np.arange(-12, 13)
        x, y = np.meshgrid(*[np.linspace(-12, 12, 81)] * 2)
        eta = RegularGridInterpolator((t, t), self.grid)((y, x))
        return x, y, eta

    def map_image(self, fig):
        x, y, eta = self.mesh()
        self.heat = ax = fig.add_axes([0.125, 0.19, 0.68, 0.75])
        db = 10 * np.log10(eta.clip(1e-15))
        img = ax.pcolormesh(x, y, db, cmap=FIELD, shading="auto", vmin=-40, vmax=0)
        ax.set_aspect("equal", adjustable="box")
        ax.set(xlim=(-12, 12), ylim=(-12, 12))
        ax.set(
            xlabel="X / µm",
            ylabel="Y / µm",
            xticks=range(-12, 13, 4),
            yticks=range(-12, 13, 4),
        )
        px, py = self.rows[-1][:2]
        ax.plot(px, py, marker="+", ms=11, mew=2, color="white")
        bar = fig.add_axes([0.835, 0.20, 0.022, 0.68])
        fig.colorbar(img, cax=bar, ticks=[-40, -30, -20, -10, 0])
        bar.set_title("dBm", fontsize=8, color=MUTED, pad=7)

    def surface_plot(self, fig):
        x, y, eta = self.mesh()
        self.surface = ax = fig.add_axes([0, 0.05, 1, 0.90], projection="3d")
        ax.plot_surface(
            x,
            y,
            eta * 100,
            cmap=FIELD,
            linewidth=0,
            rcount=45,
            ccount=45,
            vmin=0,
            vmax=100,
        )
        ax.set_box_aspect((1.4, 1.25, 0.84), zoom=1)
        ax.set(
            xlabel="X / µm",
            ylabel="Y / µm",
            zlim=(0, 100),
            xticks=[-12, 0, 12],
            yticks=[-12, 0, 12],
            zticks=[0, 50, 100],
        )
        for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
            axis.set_pane_color(PANEL)
            axis.labelpad = -4
        ax.tick_params(labelsize=7, pad=-2)
        ax.text2D(0.04, 0.93, "效率 / %", transform=ax.transAxes, color=MUTED)
