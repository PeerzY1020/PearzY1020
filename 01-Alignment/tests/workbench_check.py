"""Exercise interaction, scaling, optional native cancellation and restart."""

import json
import sys

from PySide6.QtTest import QTest

from optical_alignment.gui import ROOT, Bench, C, W
from optical_alignment.simulation import TrialDialog

app = W.QApplication([])
win = Bench()
win.setAttribute(C.Qt.WA_DontShowOnScreen, True)
win.show()


def save(widget, name):
    for _ in range(3):
        app.processEvents()
    print(name, widget.size())
    assert widget.grab().save(str(ROOT / "outputs" / (name + ".png")))


win.resize(1024, 650)
save(win, "compact")
assert win.width() == 1024 and win.height() == 650
assert win.tabs["field", 0].isChecked() and win.tabs["path", 0].isChecked()
assert win.heat.collections[0].cmap.name == "viridis"
assert (win.line.get_color(), win.best.get_color()) == ("#177ca0", "#df8139")
assert win.lines["path"][0].get_color() == "#5597b9"
win.tabs["field", 1].click()
win.tabs["path", 1].click()
save(win, "surface")
assert win.surface.collections[0].cmap.name == "viridis"
assert len(win.fit_axis.lines) == 3
win.tabs["path", 0].click()
win.tabs["field", 0].click()
win.play.click()
assert win.timer.isActive() and win.index == 1
win.advance()
win.play.click()
assert win.index == 2 and not win.timer.isActive()
win.slider.setValue(76)
QTest.keyClick(win.slider, C.Qt.Key_Right)
assert win.index == 77 and win.coords[1][1].text() == f"{win.rows[76][1]:+.3f}"
assert len(win.lines["path"][0].get_xdata()) == 77
QTest.mouseClick(win.slider, C.Qt.LeftButton, pos=win.slider.rect().center())
assert 56 <= win.index <= 58
win.canvas.draw()
x, y = win.power.transData.transform((38, -1))
d = win.canvas.devicePixelRatioF()
QTest.mouseClick(
    win.canvas,
    C.Qt.LeftButton,
    pos=C.QPoint(round(x / d), round(win.canvas.height() - y / d)),
)
assert win.index == 38, win.index
win.resize(1600, 960)
save(win, "playback")
win.seed.setText("abc")
win.go.click()
assert win.job is None and win.go.isEnabled()
win.load_record()
dialog = TrialDialog(win)
dialog.setAttribute(C.Qt.WA_DontShowOnScreen, True)
dialog.resize(960, 620)
dialog.show()
assert not dialog.open.isEnabled()
dialog.fault.setCurrentIndex(4)
dialog.run()
save(dialog, "timeout")
assert (
    not dialog.period.isEnabled() and not dialog.table.verticalScrollBar().isVisible()
)
dialog.close()
if "--native" in sys.argv:
    win.resize(1180, 730)
    win.model.setCurrentIndex(1)
    win.scan.setChecked(False)
    win.seed.setText("8808")
    for stop in (True, False):
        win.go.click()
        job = win.job
        win.start()
        assert win.job is job and not win.history.isEnabled() and win.stop.isEnabled()

        def interrupt(tag, payload):
            if tag == "sample" and payload[0] == 4:
                win.stop.click()

        if stop:
            job.data.connect(interrupt)
        loop = C.QEventLoop()
        job.finished.connect(loop.quit)
        loop.exec()
        app.processEvents()
        print(win.heading.text(), win.phase.text(), win.dest)
        assert win.go.isEnabled() and win.history.isEnabled()
        if stop:
            assert (
                json.loads((win.dest / "failure.json").read_text("utf8"))["status"]
                == "cancelled"
            )
        else:
            assert win.result["positions"] == 113 and win.result["model"] == "ficl"
            assert not (win.dest / "map.csv").exists() and win.result["success"]
win.close()
print("Workbench checks passed")
