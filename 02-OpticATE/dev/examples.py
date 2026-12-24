from pathlib import Path
from tempfile import TemporaryDirectory
from ate.engine import run
from ate.store import Store, export
from ate.plan import load_plan, SCENARIOS
from openpyxl import load_workbook

root = Path(__file__).resolve().parents[1]
p = load_plan(root / "plans/SFP-LR.json")
with TemporaryDirectory() as tmp:
    db = Store(Path(tmp) / "station.db")
    for i, scenario in enumerate([*SCENARIOS, "normal"], 1):
        sn = f"DEMO-{2 if i == 11 else i:05}"
        rid = db.start(p, sn, "DEMO-01", "Station-01", scenario, retest=i == 11)
        status, why = run(db, rid, p, sn, scenario, speed=0)
        print(rid, sn, scenario, status, why)
    print(db.stats())
    path = root / "evidence" / "仿真测试样例.xlsx"
    export(db, path)
    w = load_workbook(path)
    assert w["良率分析"]["H2"].value == "66.67%"
    assert w["良率分析"]["H3"].value == "60.00%"
    print([(t.title, t.max_row) for t in w])
    w.close()
