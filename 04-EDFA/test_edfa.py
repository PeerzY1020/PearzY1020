import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from main import Window, QApplication, QFileDialog, ASSET
from engine import *
from metrics import *
import pytest
import json


def raw_json(name):
    with zipfile.ZipFile("cosmos.zip") as z:
        member = next(p for p in z.namelist() if p.endswith("/" + name))
        return json.loads(z.read(member))


@pytest.fixture(scope="module")
def s():
    return Study.load("study.npz")


def test_counts(s):
    assert len(s.audit) == 320 and len(s.df) == 252640 and not s.audit.excluded.sum()
    assert s.df.device.nunique() == 16
    assert (s.df.groupby(["device", "target", "phase"]).size() == 3158).all()
    assert s.df.suspect.sum() == 48 and (s.df[s.df.suspect].pout == -50).all()
    assert (np.isfinite(s.spec[:, :, 0]).sum(1) == s.df.channels).all()
    assert (s.df.flat.isna() == (s.df.channels == 1)).all()


@pytest.mark.parametrize("typ", ["booster", "preamp"])
@pytest.mark.parametrize("phase", ["initial", "retest"])
def test_direct(s, typ, phase):
    d = s.df[(s.df.module == typ) & (s.df.phase == phase) & (s.df.target == 18)]
    for _, row in d.groupby("family").nth(7).iterrows():
        raw = raw_json(row.source)
        m = raw["measurement_data"][row.row - 1]
        if typ == "booster":
            info = m["roadm_dut_edfa_info"]
            a = m["roadm_dut_wss_active_channel_index"]
            x, y = (
                m["roadm_dut_wss_output_power_spectra"],
                m["roadm_dut_booster_output"],
            )
        else:
            info = m["roadm_dut_preamp_info"]
            a = m["roadm_flatten_wss_active_channel_index"]
            x, y = (
                m["roadm_dut_preamp_input_power_spectra"],
                m["roadm_dut_wss_input_power_spectra"],
            )
        g = [y[str(k)] - x[str(k)] for k in a]
        assert (
            abs(
                row.error
                - (info["output_power"] - info["input_power"] - info["target_gain"])
            )
            < 1e-6
        )
        assert np.allclose(s.gain(row.id)[np.array(a) - 1], g, atol=0.00001)
        if len(g) > 1:
            assert abs((max(g) - min(g)) - row.flat) < 0.00001
        assert abs(np.mean(g) - row.spectral_mean) < 0.00001


def test_pairs(s):
    p = match(s.df)
    b = p[p.reason == "已配对"]
    assert len(b) == 18351 and len(p) == 50496 and b.device.nunique() == 13
    assert b.id.is_unique and b.id_2.is_unique
    one, two = [s.df.loc[b[k]].reset_index(drop=True) for k in ["id", "id_2"]]
    assert one[MATCH].equals(two[MATCH])
    assert abs(two.pin - one.pin).max() < 0.200001
    assert np.allclose(two.gain - one.gain, b.drift)
    assert np.allclose(two.spectral_mean - one.spectral_mean, b.spectrum_delta)
    assert ((b.days > 123) & (b.days < 323)).all()
    assert (b.dpin.abs() == 0.20).any()
    assert (one.phase == "initial").all() and (two.phase == "retest").all()


def test_malformed_and_duplicate(tmp_path, s):
    f = next(p for p in s.audit.source if "dataset/booster/18dB/fix" in p)
    j = raw_json(f)
    j["measurement_data"] = j["measurement_data"][:2]
    j["measurement_data"][0]["roadm_dut_wss_active_channel_index"] = [0]
    for k in "ab":
        (tmp_path / f"edfa_meas_{k}.json").write_bytes(orjson.dumps(j))
    s = ingest(tmp_path)
    assert len(s.df) == 1 and s.df.row.item() == 2 and s.audit.excluded.sum() == 1
    assert "重复" in s.audit.issues.iloc[1]
    assert linked(s.df, match(s.df)).partner.isna().all()
    assert match(pd.concat([s.df, s.df])).empty


def test_empty(s):
    d = s.df[s.df.target == 15]
    assert linked(d, match(d)).partner.isna().all()


def test_gui(s, tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    w = Window(Path("absent.npz"))
    w.ready(s, linked(s.df, match(s.df)))
    w.show()
    app.processEvents()
    assert len(w.model.d) == 16
    w.nav[2].click()
    assert w.model.d.n.sum() == 18351 and (w.model.d.n == 0).sum() == 3
    w.typ.setCurrentIndex(2)
    w.site.setCurrentText("R4-CO1")
    assert w.model.d.n.item() == 0 and w.focus_data is None
    w.reset()
    w.nav[1].click()
    w.group.setCurrentIndex(1)
    assert len(w.model.d) == 7
    w.nav[3].click()
    w.target.setCurrentIndex(0)
    w.flag.setCurrentIndex(2)
    assert len(w.model.d) == 48
    file = tmp_path / "导出.csv"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(file), "csv"))
    w.export()
    assert len(pd.read_csv(file)) == 48
    w.reset()
    w.nav[3].click()
    w.export(True)
    assert len(pd.read_csv(file)) == 95
    w.flag.setCurrentIndex(6)
    assert len(w.model.d) == 18351
    w.flag.setCurrentIndex(7)
    assert len(w.model.d) == 32177
    w.phase.setCurrentIndex(1)
    assert len(w.model.d) == 32177
    w.reset()
    w.typ.setCurrentIndex(1)
    w.target.setCurrentText("27 dB")
    assert w.model.d.empty
    w.close()


def test_user_import(s, tmp_path, monkeypatch):
    import time

    app = QApplication.instance() or QApplication([])
    w = Window(Path("absent.npz"))
    w.show()
    src = s.df[
        (s.df.device == "preamp / R5-CO1")
        & (s.df.target == 18)
        & (s.df.family == "fix")
    ].source.unique()
    assert len(src) == 2
    for path in src:
        p = tmp_path / path
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_bytes(orjson.dumps(raw_json(path)))
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", lambda *a: (str(tmp_path / src[0]), "json")
    )
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a: str(tmp_path))
    for folder, n in [(False, 550), (True, 1100)]:
        w.open(folder)
        deadline = time.monotonic() + 15
        while not w.isEnabled() and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        assert w.isEnabled() and len(w.d) == n
        w.switch(2)
        assert w.model.d.eligible.item() == 550
        if not folder:
            assert w.model.d.n.item() == 0
        else:
            assert w.model.d.n.item() > 0
        w.table.doubleClicked.emit(w.model.index(0, 0))
        assert w.page == 3 and len(w.frame) > 0
        assert w.frame.partner.notna().all() if folder else w.frame.partner.isna().all()
        w.worker.wait(5000)
    w.close()


def test_audit_matching(s):
    a = s.df[s.df.target == 18]
    assert len(a[a.duplicated(MATCH + ["phase"], keep=False)]) == 64
    p = match(a)
    assert len(p[p.dpin.abs() <= 0.10]) == 10534
    assert len(p[p.dpin.abs() <= 0.30]) == 24703
    assert np.nanmin(s.gain(s.df.index[s.df.suspect])) > 0

def test_match_uses_unrounded_timestamps(s):
    pair = match(s.df).query("reason == '已配对'").iloc[0]
    data = s.df.loc[[pair.id, pair.id_2]].copy()
    for seconds, reason in [(1, "已配对"), (0, "时间顺序异常"), (-1, "时间顺序异常")]:
        data["date"] = pd.to_datetime(["2023-01-01", "2023-01-01"])
        data.loc[pair.id_2, "date"] += pd.Timedelta(seconds=seconds)
        m = match(data)
        assert m.reason.item() == reason
        sens = sensitivity(m)
        row_020 = sens[sens.tolerance == 0.2]
        assert row_020.n.item() == (1 if reason == "已配对" else 0)


def test_emit_escapes_csv_formula_injection(tmp_path):
    df = pd.DataFrame([{"device": "=CMD|'/C calc'!A0", "note": "+1+1", "val": -3.5}])
    out = tmp_path / "safe.csv"
    emit(df, out)
    text = out.read_text(encoding="utf-8-sig")
    assert "'=CMD" in text and "'+1+1" in text and "-3.5" in text
