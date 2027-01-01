import json
import math
import sqlite3
import threading
from collections import Counter

import pytest
from openpyxl import load_workbook

from station.analysis import design, spc
from station.engine import DEFAULT, PLANS, run, validate
from station.physics import ddm, encode, fit, overlap, seek, tolerance
from station.store import Store, export


def sample(mode="normal", sn="DEMO-0001", **kwargs):
    return run(sn, "A", "SMF-1310", DEFAULT, mode, **kwargs)


@pytest.mark.parametrize("p", PLANS.values())
def test_tolerance(p):
    x, z = tolerance(p["w"], p["nm"], p["loss"])
    for point in [(x, 0, 0), (0, -x, 0), (0, 0, z)]:
        assert -10 * math.log10(overlap(point, p["w"], p["nm"])) == pytest.approx(
            p["loss"]
        )


@pytest.mark.parametrize("target", [(8, -7, 32), (0, 0, 0), (-8, 8, -38), (4, -2, -21)])
def test_seek(target):
    def probe(pos, stage):
        assert all(abs(v) <= b for v, b in zip(pos, (12, 12, 60)))
        return overlap([a - b for a, b in zip(pos, target)], 4.6, 1310)

    assert seek(probe)[1] > 0.999


@pytest.mark.parametrize(
    "mode,status",
    list(
        zip(
            ("normal", "weak", "shift", "vcc", "dark", "timeout", "gap"),
            ("PASS", "FAIL", "FAIL", "FAIL", "ERROR", "ERROR", "ERROR"),
        )
    ),
)
def test_terminal(mode, status):
    r = sample(mode)
    assert r["status"] == status
    assert r["events"][-1]["stage"] == status
    assert r["zero_verified"] and r["scpi"][-1]["response"] == "0.0000000"
    assert len([s for s in r["scpi"] if s["cmd"] == "*IDN?"]) == 4
    assert len(r["checks"]) == (0 if status == "ERROR" else 10)
    if mode == "gap":
        assert len(r["liv"]) == 16


@pytest.mark.parametrize("step", [0.25, 0.5, 1.0, 2.0])
def test_scan(step):
    r = run("DEMO-0001", "A", "SMF-1310", dict(DEFAULT, step=step))
    assert r["status"] == "PASS"
    assert len(r["liv"]) == 1 + 40 / step
    assert 12.5 < r["metrics"]["ith"] < 12.6
    assert r["metrics"]["tx"] == pytest.approx(r["metrics"]["power"], abs=0.000051)
    assert r["metrics"]["slope"] == pytest.approx(0.14844, abs=0.00025)


def test_coupled():
    a, b = sample(), sample("shift")
    assert a["trace"] == b["trace"] and len(a["trace"]) == 81
    assert b["metrics"]["loss"] > a["metrics"]["loss"]
    assert b["metrics"]["power"] < a["metrics"]["power"]
    assert b["metrics"]["slope"] < a["metrics"]["slope"]
    assert a["metrics"]["power"] == pytest.approx(4.0816, abs=0.00005)


def test_cancel():
    cancel = threading.Event()

    def flag(k, v):
        if k == "liv" and v["mA"] == 8:
            cancel.set()

    r = sample(emit=flag, stop=cancel.is_set)
    assert r["status"] == "STOP" and len(r["liv"]) == 9
    assert r["zero_verified"] and not r["checks"]


def test_raw():
    raw = bytes.fromhex("fb 80 80 e8 17 70 27 10 09 c4")
    assert ddm(raw) == dict(temp=-4.5, vcc=3.3, bias=12.0, tx=1.0, rx=0.25)
    assert encode(-4.5, 3.3, 12, 1, 0.25) == raw
    with pytest.raises(ValueError):
        ddm(raw[:-1])


@pytest.mark.parametrize(
    "change",
    [
        {"step": 0.7},
        {"low": 5},
        {"temp": float("nan")},
        {"cure": 90},
        {"nm": 1270},
        {"w": 0},
    ],
)
def test_invalid(change):
    with pytest.raises(ValueError):
        validate(DEFAULT | change)


def test_invalid_curve():
    with pytest.raises(ValueError):
        fit([dict(mA=i, mW=0.1 * i) for i in range(41)])


def test_doe():
    rows, effects = design(DEFAULT)
    assert len(rows) == 32 and len(effects) == 7
    assert set(Counter((r["A"], r["B"], r["C"]) for r in rows).values()) == {4}
    assert effects["A"] == pytest.approx(sum(r["loss_dB"] * r["A"] for r in rows) / 16)
    assert design(DEFAULT) == (rows, effects)


def test_spc():
    items = [
        dict(
            lot="A",
            product="S",
            plan=DEFAULT,
            attempt=1,
            status="PASS",
            sn=f"S{i}",
            id=i,
            metrics=dict(power=4 + 0.03 * (-1) ** i),
        )
        for i in range(40)
    ]
    items[32]["metrics"]["power"] = 2.4
    items[32]["status"] = "FAIL"
    d = spc(items)
    assert d["flags"] == [32] and d["jumps"] == [32, 33]
    assert d["sigma"] == pytest.approx(0.06 / 1.128)
    assert d["cpk"] == pytest.approx(0.6 / (3 * d["sigma"]))
    assert "cpk" not in spc(items[:19])
    assert spc([items[0]] * 30).get("cpk") is None
    items[0]["lot"] = "B"
    with pytest.raises(ValueError):
        spc(items)


def test_store(tmp_path):
    db = Store(tmp_path)
    r = sample()
    db.insert(r)
    with pytest.raises(sqlite3.IntegrityError):
        db.insert(r)
    db.insert(sample("weak", attempt=2))
    db.insert(sample("timeout", "ERR"))
    db.insert(run("T", "A", "SMF-1310", dict(DEFAULT, temp=30.0)))
    assert db.attempt("SMF-1310", r["sn"]) == 3
    assert db.get(1) == r and len(db.history("DEMO")) == 2
    assert db.cohort(r)["ids"] == [1]
    db.save("SMF-1310", dict(DEFAULT, temp=40.0))
    assert db.get(1)["plan"] == DEFAULT
    assert Store(tmp_path).plans()["SMF-1310"]["temp"] == 40.0


@pytest.mark.parametrize("mode", ["normal", "gap", "dark"])
def test_export(tmp_path, mode):
    db = Store(tmp_path)
    r = sample(mode)
    db.insert(r)
    dest = export(db, r)
    info = json.loads((dest / "record.json").read_text(encoding="utf-8"))
    assert info["record"] == r and len(info["doe"]) == 32
    assert (dest / "XYZ.csv").read_bytes().startswith(b"\xef\xbb\xbf")
    book = load_workbook(dest / "report.xlsx", read_only=True)
    assert book["XYZ"].max_row == len(r["trace"]) + 1
    assert book["SCPI"].max_row == len(r["scpi"]) + 1
    book.close()


def test_snapshot_limit():
    r = sample()
    change = dict(DEFAULT, loss=r["metrics"]["loss"])
    out = run("DEMO-0001", "A", "SMF-1310", change)
    assert out["checks"][0]["result"] == "PASS"

def test_cohort_matches_equal_numeric_settings(tmp_path):
    db = Store(tmp_path)
    first = sample()
    db.insert(first)
    second = run("OTHER", "A", "SMF-1310", dict(DEFAULT, temp=25, step=1))
    db.insert(second)
    db.insert(run("DIFFERENT", "A", "SMF-1310", dict(DEFAULT, temp=26)))
    for row in (first, second):
        assert db.cohort(row)["ids"] == [1, 2]


def test_spc_baseline_unstable_pauses_capability():
    items = [
        dict(
            lot="A",
            product="S",
            plan=DEFAULT,
            attempt=1,
            status="PASS",
            sn=f"B{i}",
            id=i,
            metrics=dict(power=4 + 0.03 * (-1) ** i),
        )
        for i in range(25)
    ]
    items[5]["metrics"]["power"] = 1.5
    d = spc(items)
    assert d["baseline_stable"] is False
    assert d["stable"] is False
    assert d["cp"] is None and d["cpk"] is None


def test_encode_clamps_out_of_range_and_store_missing_id(tmp_path):
    from station.physics import ddm, encode

    raw = encode(200.0, -1.0, 200.0, 9.9, -0.5)
    decoded = ddm(raw)
    assert decoded["vcc"] == 0.0 and decoded["rx"] == 0.0
    assert decoded["tx"] == pytest.approx(6.5535)
    db = Store(tmp_path)
    with pytest.raises(KeyError):
        db.get(99999)
