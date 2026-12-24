from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .style import BLUE, Chart, icon


class Replay(QWidget):
    """One cursor for both plots. Measurements and database are read-only here."""

    def __init__(self, ber, power):
        super().__init__()
        self.plots = ber, power
        self.timer = QTimer(self)
        self.timer.setInterval(220)
        self.timer.timeout.connect(self.advance)
        bar = QHBoxLayout(self)
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(10)
        self.play = QPushButton()
        self.play.setObjectName("text")
        self.play.setCursor(Qt.PointingHandCursor)
        self.play.clicked.connect(self.toggle)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setObjectName("scanCursor")
        self.slider.setAccessibleName("扫描采样点")
        self.slider.valueChanged.connect(self.move)
        self.slider.sliderPressed.connect(self.pause)
        self.summary = QLabel()
        self.summary.setObjectName("current")
        self.summary.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.summary.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        bar.addWidget(self.play)
        bar.addWidget(self.slider, 1)
        bar.addWidget(self.summary)
        for plot in self.plots:
            plot.picked.connect(self.pick)
        self.reset(1e-9)

    def reset(self, target):
        self.pause()
        for plot in self.plots:
            plot.reset(target)
        self.slider.setRange(0, 0)
        self.slider.setEnabled(False)
        self.play.setEnabled(False)
        self.summary.setText("0 / 0")

    def add(self, row):
        for plot in self.plots:
            plot.add(row)
        n = len(self.plots[0].points)
        self.slider.setMaximum(n - 1)
        self.slider.setValue(n - 1)
        if n == 1:
            self.move(0)

    def enable(self):
        available = len(self.plots[0].points) > 1
        self.slider.setEnabled(available)
        self.play.setEnabled(available)
        for plot in self.plots:
            plot.interactive = available
            if available:
                plot.setCursor(Qt.CrossCursor)
            plot.update()

    def pick(self, i):
        self.pause()
        self.slider.setValue(i)

    def move(self, i):
        data = self.plots[0].points
        if not data:
            return
        a, rx, ber, _ = data[i]
        self.summary.setText(
            f"VOA  {a:g} dB     Rx  {rx:g} dBm     BER  {ber:.2e}       {i + 1} / {len(data)}"
        )
        for plot in self.plots:
            plot.cursor = i
            plot.update()

    def pause(self):
        self.timer.stop()
        self.play.setIcon(icon("play", BLUE))
        self.play.setText("回放")

    def toggle(self):
        if self.timer.isActive():
            self.pause()
        else:
            if self.slider.value() == self.slider.maximum():
                self.slider.setValue(0)
            self.timer.start()
            self.play.setText("暂停")
            self.play.setIcon(icon("pause", BLUE))

    def advance(self):
        self.slider.setValue(self.slider.value() + 1)
        if self.slider.value() >= self.slider.maximum():
            self.pause()


class HistoryScan(QWidget):
    def __init__(self, rows, target):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 6)
        a, b = Chart(), Chart(True)
        self.replay = Replay(a, b)
        self.replay.reset(target)
        for plot, name, weight in [
            (a, f"误码率 BER      ·      门限 {target:g}", 3),
            (b, "接收光功率 / dBm", 2),
        ]:
            lay.addWidget(QLabel(name))
            lay.addWidget(plot, weight)
        lay.addWidget(self.replay)
        for r in rows:
            self.replay.add((r["att"], r["rx"], r["ber"], r["good"]))
        self.replay.enable()

    def hideEvent(self, event):
        self.replay.pause()
        super().hideEvent(event)
