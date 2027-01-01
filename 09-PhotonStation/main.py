import os
import sys
from pathlib import Path

from PySide6.QtCore import QLockFile, Qt, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from station.store import Store
from station.ui import Window


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    root = (
        Path(sys.executable if getattr(sys, "frozen", False) else __file__)
        .resolve()
        .parent
    )
    data = Path(os.getenv("PHOTON_DATA", root / "data")).resolve()
    try:
        data.mkdir(exist_ok=True, parents=True)
        lock = QLockFile(str(data / "station.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(100):
            raise RuntimeError("工位已打开或数据目录不可写")
        win = Window(Store(data))
    except Exception as e:
        if os.getenv("PHOTON_HIDDEN"):
            raise
        QMessageBox.critical(None, "启动失败", str(e))
        return 1
    if os.getenv("PHOTON_HIDDEN") or "--verify" in sys.argv:
        win.setAttribute(Qt.WA_DontShowOnScreen)
    else:
        rect = app.primaryScreen().availableGeometry()
        win.resize(min(rect.width() - 35, 1360), min(rect.height() - 60, 910))
    win.show()
    if "--verify" in sys.argv:

        def done():
            if not win.current or win.current["status"] != "PASS":
                app.exit(2)
                return
            win.grab().save(str(data / "verified.png"))
            win.write_files()
            win.goto(2)
            win.goto(3)
            app.exit(0 if win.path and (win.path / "report.xlsx").exists() else 3)

        def start():
            win.go.click()
            if win.job is None or not win.job.isRunning():
                QTimer.singleShot(200, done)
            else:
                win.job.finished.connect(lambda: QTimer.singleShot(200, done))

        QTimer.singleShot(200, start)
        QTimer.singleShot(40000, lambda: app.exit(4))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
