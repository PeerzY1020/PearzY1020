import os
os.environ['QT_QPA_PLATFORM']='windows'
from optical_alignment.gui import W, Bench, ROOT, C
import sys
app=W.QApplication([])
window=Bench()
window.setAttribute(C.Qt.WA_DontShowOnScreen,True)
window.show()
app.processEvents()
def capture():
    app.processEvents()
    assert window.progress.value()==138, window.phase.text()
    assert len(window.rows)==113
    assert window.grab().save(str(ROOT/"outputs"/"bench.png"))
    print(window.phase.text(),window.caption.text())
if "--run" in sys.argv:
    window.seed.setText("8807")
    window.go.click()
    window.job.finished.connect(app.quit)
    app.exec()
capture()
window.close()

