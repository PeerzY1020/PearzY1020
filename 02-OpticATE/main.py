import os
import sys
from pathlib import Path

from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QApplication, QMessageBox

from ate.ui import Window


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    root = (
        Path(sys.executable if getattr(sys, "frozen", False) else __file__)
        .resolve()
        .parent
    )
    data = Path(os.getenv("OPTICATE_DATA", root / "data")).resolve()
    try:
        data.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(data / "station.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(50):
            raise RuntimeError("该工位已打开，或数据目录不可写。请检查目录权限。")
        window = Window(root, data)
    except Exception as exc:
        QMessageBox.critical(
            None, "无法启动 OpticATE", f"请检查 plans、data 目录与默认方案。\n{exc}"
        )
        return 1
    if os.getenv("OPTICATE_HIDDEN"):
        from PySide6.QtCore import Qt

        window.setAttribute(Qt.WA_DontShowOnScreen)
        window.resize(1270, 868)
    window.show()
    if "--verify" in sys.argv:
        from PySide6.QtCore import QTimer

        def done():
            window.grab().save(str(data / "verification.png"))
            from ate.store import export

            export(window.store, data / "verification.xlsx", window.current)
            app.exit(0 if window.state.text().endswith("PASS") else 2)

        def start():
            window.start.click()
            window.worker.finished.connect(done)

        QTimer.singleShot(200, start)
        QTimer.singleShot(30000, lambda: app.exit(4))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
