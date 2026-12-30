import json
from pathlib import Path
import threading
from openpyxl import load_workbook
import pytest
from ate.engine import run, Sequence
from ate.plan import load_plan, judge
from ate.store import Store, Duplicate, export

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def p():
    return load_plan(ROOT / "plans/SFP-LR.json")


@pytest.fixture
def db(tmp_path):
    return Store(tmp_path / "station.db")


def execute(db, p, scenario="normal", sn="SN-001", retest=False, **kwargs):
    rid = db.start(p, sn, "LOT-01", "Station-01", scenario, retest)
    status, reason = run(db, rid, p, sn, scenario, speed=0, **kwargs)
    assert db.last(sn)["status"] == status and db.last(sn)["reason"] == reason
    return status, reason, db.detail(rid)


@pytest.mark.parametrize(
    "scenario,expected,count,reason",
    [
        ("normal", "PASS", 6, ""),
        ("low", "FAIL", 6, "发射光功率"),
        ("weak", "FAIL", 6, "接收灵敏度"),
        ("edge", "PASS", 6, ""),
        ("recover", "PASS", 6, ""),
        ("empty", "ERROR", 0, "3 次"),
        ("timeout", "ERROR", 0, "超时"),
        ("disconnect", "ERROR", 0, "连接失败"),
        ("unit", "ERROR", 0, "mW"),
        ("abort", "INCOMPLETE", 3, "中断"),
    ],
)
def test_scenarios(p, db, scenario, expected, count, reason):
    status, why, detail = execute(db, p, scenario)
    assert status == expected and reason in why
    assert len(detail["results"]) == count
    if scenario in ("recover", "empty", "timeout"):
        assert sum("重试" in r["message"] for r in detail["logs"]) == (
            1 if scenario == "recover" else 2
        )
    if scenario == "edge":
        assert detail["results"][0]["value"] == p["limits"]["tx"]["min"]
    if scenario == "normal":
        assert (
            len({r["instrument"] for r in detail["trace"] if r["command"] == "*IDN?"})
            == 6
        )
        pts = detail["samples"]
        assert all(
            a["rx"] - b["rx"] == pytest.approx(b["att"] - a["att"])
            and a["ber"] <= b["ber"]
            for a, b in zip(pts, pts[1:])
        )
        assert pts[-2]["ber"] <= p["target_ber"] < pts[-1]["ber"]
        assert detail["results"][-1]["value"] == pts[-2]["rx"]


@pytest.mark.parametrize("file", ["SFP-LR.json", "SFP-SR.yaml", "SFP-HOT.xlsx"])
def test_plans(db, file):
    config = load_plan(ROOT / "plans" / file)
    assert execute(db, config)[0] in {"PASS", "FAIL"}


@pytest.mark.parametrize(
    "field,value",
    [
        ("step_db", 0),
        ("target_ber", float("nan")),
        ("retries", True),
        ("temperature", 200),
        ("timeout_ms", 1.5),
        ("model", ""),
    ],
)
def test_bad_config(p, db, field, value):
    p[field] = value
    with pytest.raises(ValueError):
        execute(db, p)
    assert not db.history()


@pytest.mark.parametrize(
    "a,b,u",
    [(9, 2, "dBm"), (None, None, "dBm"), (-9, 2, "mW"), (float("inf"), 2, "dBm")],
)
def test_bad_limits(p, db, a, b, u):
    p["limits"]["tx"] = {"min": a, "max": b, "unit": u}
    with pytest.raises(ValueError):
        execute(db, p)
    assert not db.history()


@pytest.mark.parametrize(
    "ext,text", [("yaml", "model: A\nmodel: B"), ("json", '{"model":"A","model":"B"}')]
)
def test_duplicate_keys(tmp_path, ext, text):
    path = tmp_path / ("duplicate." + ext)
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="重复"):
        load_plan(path)


def test_boundaries(p):
    for d in p["limits"].values():
        for k in ("min", "max"):
            if d[k] is not None:
                assert judge(d[k], d)[0] == "PASS"


def test_cancel_scan(db, p):
    event = threading.Event()

    def sink(k, v):
        if k == "sample":
            event.set()

    status, why, data = execute(db, p, stop=event, emit=sink)
    assert status == "INCOMPLETE" and "操作员" in why
    assert len(data["results"]) == 5 and len(data["samples"]) == 1
    command, value = data["trace"][-1]["command"].split()
    assert command == "SOUR:ATT" and float(value) == p["attenuation"]


def test_recovery(db, p):
    rid = db.start(p, "ABC", "B", "S", "normal")
    db.write(
        "INSERT INTO results VALUES(?,?,?,?,?,?,?,?)",
        (rid, "vcc", 3, 3.3, 3.5, "V", "PASS", ""),
    )
    db.recover()
    assert db.last("ABC")["status"] == "INCOMPLETE"
    assert len(db.detail(rid)["results"]) == 1


def test_retest_yield_and_xlsx(tmp_path, db, p):
    execute(db, p, "low")
    with pytest.raises(Duplicate):
        execute(db, p, sn="sn-001")
    with pytest.raises(Duplicate):
        execute(db, p, sn="NEW", retest=True)
    with pytest.raises(Duplicate):
        execute(db, {**p, "model": "other"}, retest=True)
    execute(db, p, retest=True)
    execute(db, p, "disconnect", "SN-002")
    execute(db, p, "abort", "SN-003")
    assert db.stats() == dict(
        total=4,
        passed=1,
        valid=2,
        failed=1,
        errors=1,
        incomplete=1,
        first_pass=0,
        first_valid=1,
    )
    assert len(db.history("lot-01", "PASS")) == 1
    assert db.last("SN-001")["attempt"] == 2
    assert json.loads(db.last("SN-001")["plan"]) == p
    path = tmp_path / "报告.xlsx"
    export(db, path)
    w = load_workbook(path)
    assert len(w.sheetnames) == 7 and w["测试记录"].max_row == 5
    assert (
        w["良率分析"]["H2"].value == "50.00%" and w["良率分析"]["H3"].value == "0.00%"
    )
    assert w["项目明细"].max_row == 16 and w["SCPI"].max_row > 30
    w.close()
    export(db, path, 3)
    w = load_workbook(path)
    assert w["测试记录"].max_row == 2 and w["良率分析"]["H2"].value == "—"
    w.close()


def test_same_sn_repeatable(p, db):
    first = execute(db, p)
    second = execute(db, p, retest=True)
    assert [i["value"] for i in first[2]["results"]] == [
        i["value"] for i in second[2]["results"]
    ]


def test_illegal_transition():
    with pytest.raises(RuntimeError):
        Sequence().finish("PASS")
    with pytest.raises(RuntimeError):
        Sequence().enter("sens")

def test_rejected_step_cannot_skip_connection():
    seq = Sequence()
    with pytest.raises(RuntimeError):
        seq.enter("CONFIGURE")
    with pytest.raises(RuntimeError):
        seq.enter("CONFIGURE")
    seq.enter("CONNECT")
    seq.finish("ERROR")
    with pytest.raises(RuntimeError):
        seq.finish("INCOMPLETE")
    with pytest.raises(RuntimeError):
        seq.enter("CONFIGURE")


@pytest.mark.parametrize("reading", [float("nan"), float("inf"), -float("inf")])
def test_nonfinite_measurements_cannot_pass(reading):
    with pytest.raises(ValueError):
        judge(reading, {"min": None, "max": 1, "unit": "dBm"})
