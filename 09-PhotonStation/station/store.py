import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from .analysis import design, spc
from .engine import PLANS, key, validate


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "station.db"
        with closing(self.db()) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=NORMAL")
            db.executescript("""
            CREATE TABLE IF NOT EXISTS plans(product TEXT PRIMARY KEY, config TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, start TEXT, product TEXT,sn TEXT,
            lot TEXT,attempt INTEGER, status TEXT, reason TEXT, config TEXT, payload TEXT,
            UNIQUE(product,sn,attempt));
            CREATE INDEX IF NOT EXISTS cohort ON runs(product,lot,config,attempt);
            """)
            db.executemany(
                "INSERT OR IGNORE INTO plans VALUES (?,?)",
                [(n, key(p)) for n, p in PLANS.items()],
            )

    def db(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        return db

    def plans(self):
        with closing(self.db()) as db:
            return {r[0]: json.loads(r[1]) for r in db.execute("SELECT * FROM plans")}

    def save(self, name, p):
        validate(p)
        with closing(self.db()) as db, db:
            db.execute("INSERT OR REPLACE INTO plans VALUES(?,?)", (name, key(p)))

    def attempt(self, product, sn):
        with closing(self.db()) as db:
            return db.execute(
                "SELECT coalesce(max(attempt),0)+1 FROM runs WHERE product=? AND sn=?",
                (product, sn),
            ).fetchone()[0]

    def insert(self, r):
        with closing(self.db()) as db, db:
            cur = db.execute(
                "INSERT INTO runs(start,product,sn,lot,attempt,status,reason,config,payload) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    *(
                        r[k]
                        for k in [
                            "start",
                            "product",
                            "sn",
                            "lot",
                            "attempt",
                            "status",
                            "reason",
                        ]
                    ),
                    key(r["plan"]),
                    json.dumps(r, ensure_ascii=False, allow_nan=False),
                ),
            )
            r["id"] = cur.lastrowid

    def history(self, query=""):
        with closing(self.db()) as db:
            return db.execute(
                "SELECT id,start,product,sn,lot,attempt,status,reason FROM runs WHERE instr(sn,?) OR instr(lot,?) OR instr(product,?) ORDER BY id DESC",
                (query,) * 3,
            ).fetchall()

    def get(self, i):
        with closing(self.db()) as db:
            row = db.execute("SELECT payload FROM runs WHERE id=?", (i,)).fetchone()
            if row is None:
                raise KeyError(f"未找到记录 #{i}")
            return dict(json.loads(row[0]), id=i)

    def cohort(self, r):
        with closing(self.db()) as db:
            plan_key = key(r["plan"])
            items = db.execute(
                """SELECT id,sn,status,attempt,config,json_extract(payload,'$.metrics.power') FROM runs
            WHERE product=? AND lot=? AND attempt=1 AND status IN ('PASS','FAIL') ORDER BY id""",
                (r["product"], r["lot"]),
            )
            return spc(
                [
                    dict(
                        id=i,
                        sn=sn,
                        status=status,
                        attempt=a,
                        metrics=dict(power=p),
                        lot=r["lot"],
                        product=r["product"],
                        plan=r["plan"],
                    )
                    for i, sn, status, a, config, p in items
                    # Legacy JSON may store a setting as either 25 or 25.0.
                    if config == plan_key or json.loads(config) == r["plan"]
                ]
            )


def export(store, r):
    import pandas as pd

    dest = (
        store.root / "exports" / f"Run-{r['id']:05d}-{datetime.now():%Y%m%d-%H%M%S-%f}"
    )
    dest.mkdir(parents=True)
    rows, effects = design(r["plan"])
    control = store.cohort(r)
    obj = dict(record=r, doe=rows, effects=effects, spc=control)
    (dest / "record.json").write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8"
    )
    frames = {
        "记录": [{k: v for k, v in r.items() if not isinstance(v, (dict, list))}],
        "参数": [r["plan"]],
        "指标": [r["metrics"]],
        "判定": r["checks"],
        "XYZ": r["trace"],
        "LIV": r["liv"],
        "事件": r["events"],
        "SCPI": r["scpi"],
        "DOE": rows,
        "效应": [effects],
    }
    if control:
        frames["SPC"] = [
            dict(
                id=i,
                sn=control["sn"][j],
                power=p,
                mr=control["mr"][j - 1] if j else None,
                I_alarm=j in control.get("flags", []),
                MR_alarm=j in control.get("jumps", []),
            )
            for j, (i, p) in enumerate(zip(control["ids"], control["values"]))
        ]
        frames["控制限"] = [
            {k: v for k, v in control.items() if not isinstance(v, list)}
        ]
    def safe_cell(v):
        if isinstance(v, str) and v and v[0] in ("=", "+", "-", "@", "\t", "\r"):
            return "'" + v
        return v

    with pd.ExcelWriter(dest / "report.xlsx", engine="openpyxl") as writer:
        for name, data in frames.items():
            frame = pd.DataFrame(data)
            for col in frame.select_dtypes(include=["object", "string"]).columns:
                frame[col] = frame[col].map(safe_cell)
            frame.to_csv(dest / f"{name}.csv", index=False, encoding="utf-8-sig")
            frame.to_excel(writer, index=False, sheet_name=name, freeze_panes=(1, 0))
            ws = writer.sheets[name]
            ws.auto_filter.ref = ws.dimensions
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = min(
                    52, max(13, max(len(str(c.value)) for c in col) * 1.3 + 3)
                )
    return dest
