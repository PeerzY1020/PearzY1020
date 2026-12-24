"""Exercise both history modes and every fault preset without moving the mouse."""
from optical_alignment.gui import W,C,Bench,ROOT
from optical_alignment.simulation import TrialDialog,FAULTS
import json

app=W.QApplication([])
bench=Bench()
bench.setAttribute(C.Qt.WA_DontShowOnScreen,True)
bench.show()
app.processEvents()
assert bench.history.count()>=3
seen=set()
for index in range(bench.history.count()):
    dest=bench.history.itemData(index)
    mode=(dest.parent.name,(dest/"map.csv").exists())
    if mode in seen: continue
    seen.add(mode)
    bench.history.setCurrentIndex(index)
    app.processEvents()
    assert len(bench.rows)==113 and bench.progress.value()==138 and bench.dest==dest
    if mode==("pop",False):
        assert len(bench.fit_axis.lines)==3
        assert bench.grab().save(str(ROOT/"outputs"/"fit.png"))
assert {("pop",True),("pop",False),("joint",True)}.issubset(seen)
dialog=TrialDialog(bench)
dialog.setAttribute(C.Qt.WA_DontShowOnScreen,True)
dialog.show()
dialog.seed.setText("20261224")
dialog.noise.setValue(.035)
for i in reversed(range(len(FAULTS))):
    dialog.fault.setCurrentIndex(i)
    dialog.run()
    app.processEvents()
    records=json.loads((dialog.folder/"trials.json").read_text(encoding="utf8"))["results"]
    assert len(records)==4
    print(dialog.fault.currentText(),[r["failure_reason"] for r in records])
    for row in range(4):
        dialog.table.setCurrentCell(row,0)
        app.processEvents()
    if i in (1,2,4,5,6):
        assert all(not r["success"] for r in records)
assert dialog.grab().save(str(ROOT/"outputs"/"simulation.png"))
dialog.close()
bench.close()
print("Modes",seen)
