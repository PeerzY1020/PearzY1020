import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from .plan import ITEMS, SCENARIOS, ident, validate

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(
 id INTEGER PRIMARY KEY, started TEXT, finished TEXT, sn TEXT, model TEXT,
 batch TEXT, station TEXT, attempt INTEGER, revision TEXT, scenario TEXT, status TEXT,
 reason TEXT, plan TEXT, UNIQUE(sn,attempt));
CREATE TABLE IF NOT EXISTS results(
 run INTEGER REFERENCES runs, item TEXT, low REAL, value REAL, high REAL,
 unit TEXT, verdict TEXT, reason TEXT, PRIMARY KEY(run,item));
CREATE TABLE IF NOT EXISTS samples(
 run INTEGER REFERENCES runs, att REAL, rx REAL, ber REAL, good INTEGER, PRIMARY KEY(run,att));
CREATE TABLE IF NOT EXISTS logs(run INTEGER REFERENCES runs, time TEXT, message TEXT);
CREATE TABLE IF NOT EXISTS trace(run INTEGER REFERENCES runs, instrument TEXT, command TEXT, response TEXT);
CREATE INDEX IF NOT EXISTS idx_logs ON logs(run);
CREATE INDEX IF NOT EXISTS idx_trace ON trace(run);
"""


def now():
    return datetime.now().isoformat(" ", timespec="milliseconds")


class Duplicate(ValueError):
    pass


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(exist_ok=True, parents=True)
        with self.db() as db:
            db.executescript(SCHEMA)
            db.execute("PRAGMA journal_mode=WAL")

    @contextmanager
    def db(self):
        con = sqlite3.connect(self.path, timeout=5)
        con.row_factory = sqlite3.Row
        try:
            con.execute("PRAGMA foreign_keys=ON")
            with con:
                yield con
        finally:
            con.close()

    def write(self, sql, args):
        with self.db() as db:
            return db.execute(sql, args).lastrowid

    def rows(self, sql, *args):
        with self.db() as db:
            return [dict(r) for r in db.execute(sql, args)]

    def recover(self):
        self.write(
            "UPDATE runs SET finished=?,status='INCOMPLETE',reason='上次程序退出，测试未完成' WHERE status='RUNNING'",
            (now(),),
        )

    def last(self, sn):
        return next(
            iter(
                self.rows("SELECT * FROM runs WHERE sn=? ORDER BY id DESC LIMIT 1", sn)
            ),
            None,
        )

    def start(self, p, sn, batch, station, scenario, retest=False):
        validate(p)
        sn = sn.strip().upper()
        if not all(map(ident, (sn, batch, station))):
            raise ValueError("请填写有效的 SN、批次与工位，限 48 字符")
        if scenario not in SCENARIOS:
            raise ValueError("未知场景")
        if scenario in ("low", "edge") and p["limits"]["tx"]["min"] is None:
            raise ValueError("该场景需要发射功率下限")
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            prev = db.execute(
                "SELECT * FROM runs WHERE sn=? ORDER BY id DESC LIMIT 1", (sn,)
            ).fetchone()
            if prev:
                if prev["status"] == "RUNNING":
                    raise Duplicate("该 SN 正在测试")
                if not retest:
                    raise Duplicate(
                        f"重复 SN · 上次 #{prev['id']} {prev['status']}，请点复测"
                    )
                if prev["model"] != p["model"]:
                    raise Duplicate("同一 SN 的产品型号须保持一致")
            elif retest:
                raise Duplicate("未找到该 SN，请先进行首测")
            return db.execute(
                """INSERT INTO runs(started,sn,model,batch,station,attempt,revision,scenario,status,reason,plan)
                VALUES(?,?,?,?,?,?,?,?,'RUNNING','',?)""",
                (
                    now(),
                    sn,
                    p["model"],
                    batch,
                    station,
                    prev["attempt"] + 1 if prev else 1,
                    p["revision"],
                    scenario,
                    json.dumps(p, ensure_ascii=False),
                ),
            ).lastrowid

    def finish(self, rid, status, reason, trace):
        with self.db() as db:
            db.executemany(
                "INSERT INTO trace VALUES(?,?,?,?)", ((rid, *x) for x in trace)
            )
            db.execute(
                "UPDATE runs SET finished=?,status=?,reason=? WHERE id=?",
                (now(), status, reason, rid),
            )

    def history(self, term="", status=""):
        return self.rows(
            """SELECT * FROM runs WHERE (instr(upper(sn),upper(?)) OR instr(upper(batch),upper(?)))
        AND (?='' OR status=?) ORDER BY id DESC""",
            term,
            term,
            status,
            status,
        )

    def detail(self, rid):
        with self.db() as db:
            return {
                t: [
                    dict(r)
                    for r in db.execute(
                        f"SELECT * FROM {t} WHERE run=? ORDER BY rowid", (rid,)
                    )
                ]
                for t in ("results", "samples", "logs", "trace")
            }

    def stats(self):
        return self.rows("""SELECT count(*) total,
        COALESCE(sum(status='PASS'), 0) passed,
        COALESCE(sum(status IN ('PASS','FAIL')), 0) valid,
        COALESCE(sum(status='FAIL'), 0) failed,
        COALESCE(sum(status='ERROR'), 0) errors,
        COALESCE(sum(status='INCOMPLETE'), 0) incomplete,
        COALESCE(sum(status='PASS' AND attempt=1), 0) first_pass,
        COALESCE(sum(status IN ('PASS','FAIL') AND attempt=1), 0) first_valid
        FROM runs""")[0]


def export(store, path, rid=None):
    import os
    import tempfile

    import pandas as pd
    from openpyxl.styles import Font, PatternFill

    path = Path(path)
    if path.suffix.lower() != ".xlsx":
        raise ValueError("请使用 .xlsx 文件名")
    runs = (
        store.history()
        if rid is None
        else store.rows("SELECT * FROM runs WHERE id=?", rid)
    )
    if not runs:
        raise ValueError("没有可导出的记录")
    ids = {r["id"] for r in runs}
    data = {}
    for table in ("results", "samples", "logs", "trace"):
        rows = (
            store.rows(f"SELECT * FROM {table} WHERE run=? ORDER BY rowid", rid)
            if rid is not None
            else store.rows(f"SELECT * FROM {table} ORDER BY rowid")
        )
        data[table] = [r for r in rows if r["run"] in ids]
    df = pd.DataFrame(runs)
    overview = []

    def summarize(label, group):
        counts = group.status.value_counts()
        passes = int(counts.get("PASS", 0))
        n = passes + int(counts.get("FAIL", 0))
        overview.append(
            [
                label,
                len(group),
                n,
                passes,
                n - passes,
                int(counts.get("ERROR", 0)),
                int(counts.get("INCOMPLETE", 0)),
                f"{passes / n:.2%}" if n else "—",
            ]
        )

    summarize("全部测试（含复测）", df)
    summarize("仅首测", df[df.attempt == 1])
    for (model, batch), g in df.groupby(["model", "batch"]):
        summarize(f"{model} / {batch}", g)
    for row in data["results"]:
        row["item"] = ITEMS[row["item"]][0]
    df["scenario"] = df.scenario.map(SCENARIOS)
    frames = {
        "良率分析": pd.DataFrame(
            overview,
            columns=[
                "范围",
                "记录",
                "有效测试",
                "通过",
                "不合格",
                "设备异常",
                "未完成",
                "通过率",
            ],
        ),
        "测试记录": df.drop(columns="plan").set_axis(
            "编号 开始时间 结束时间 SN 型号 批次 工位 测试次数 版本 场景 状态 原因".split(),
            axis=1,
        ),
        "方案快照": df[["id", "plan"]],
    }
    for key, title, cols in [
        ("results", "项目明细", "编号 项目 下限 测量值 上限 单位 判定 原因"),
        ("samples", "灵敏度扫描", "编号 衰减_dB 接收功率_dBm BER 达标"),
        ("logs", "测试日志", "编号 时间 内容"),
        ("trace", "SCPI", "编号 仪器 命令 应答"),
    ]:
        frames[title] = pd.DataFrame(
            [list(x.values()) for x in data[key]], columns=cols.split()
        )
    def safe_cell(v):
        if isinstance(v, str) and v and v[0] in ("=", "+", "-", "@", "\t", "\r"):
            return "'" + v
        return v

    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".xlsx")
    os.close(fd)
    try:
        with pd.ExcelWriter(tmp, engine="openpyxl") as writer:
            for name, frame in frames.items():
                out_frame = frame.copy()
                for col in out_frame.select_dtypes(include=["object", "string"]).columns:
                    out_frame[col] = out_frame[col].map(safe_cell)
                out_frame.to_excel(writer, sheet_name=name, index=False)
                sheet = writer.sheets[name]
                sheet.freeze_panes = "B2"
                sheet.auto_filter.ref = sheet.dimensions
                for c in sheet[1]:
                    c.font = Font(color="FFFFFF", bold=True)
                    c.fill = PatternFill("solid", fgColor="133B54")
                    sheet.column_dimensions[c.column_letter].width = (
                        55 if c.value in ("内容", "原因", "plan", "应答") else 26
                    )
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)
