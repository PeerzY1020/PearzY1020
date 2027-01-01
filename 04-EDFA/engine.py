"""COSMOS single-stage measurements. Row ids index the two spectrum matrices."""

from pathlib import Path
from dataclasses import dataclass
from datetime import datetime

import hashlib, zipfile, io
import numpy as np
import orjson
import pandas as pd

GHZ = np.arange(191350, 196051, 50)
NM = 299792458 / GHZ
FAMILIES = ["fix", "extraLow", "random", "extraRandom"]
KEYS = {
    "booster": (
        "roadm_dut_edfa_info",
        "roadm_dut_wss",
        "roadm_dut_wss_output_power_spectra",
        "roadm_dut_booster_output",
    ),
    "preamp": (
        "roadm_dut_preamp_info",
        "roadm_flatten_wss",
        "roadm_dut_preamp_input_power_spectra",
        "roadm_dut_wss_input_power_spectra",
    ),
}
TOL = 0.20
LIMITS = (0.50, 1.2, 0.20)
COLS = "source row module site date phase target family loading attenuation repeat channels mask pin pout mode tilt".split()


def files(path):
    path = Path(path)

    def accept(s):
        p = Path(s)
        return (
            p.suffix.lower() == ".json"
            and p.name.startswith("edfa_meas_")
            and "live_comp_data_new" not in p.parts
        )

    if path.is_dir():
        paths = sorted(p for p in path.rglob("*.json") if accept(p))
        if not paths:
            paths = sorted(path.glob("*.json"))
        for p in paths:
            yield p.relative_to(path).as_posix(), p.read_bytes(), p.as_posix()
    elif path.suffix.lower() == ".zip":
        max_member = 64 * 1024 * 1024
        max_total = 1024 * 1024 * 1024
        total_read = 0
        with zipfile.ZipFile(path) as z:
            for n in sorted(z.namelist()):
                if accept(n):
                    info = z.getinfo(n)
                    if info.file_size > max_member:
                        raise ValueError(f"压缩包内文件过大: {n}")
                    total_read += info.file_size
                    if total_read > max_total:
                        raise ValueError("压缩包解压总大小超限")
                    yield (
                        (
                            n.split("/", 1)[1]
                            if n.startswith("COSMOS-EDFA-Dataset-")
                            else n
                        ),
                        z.read(n),
                        n,
                    )
    else:
        yield path.name, path.read_bytes(), path.as_posix()


def parse(r, typ):
    info, wss, ik, ok = KEYS[typ]
    a = r[info]
    active = sorted(map(int, r[wss + "_active_channel_index"]))
    if (
        not active
        or active[0] < 1
        or active[-1] > 95
        or len(set(active)) != len(active)
        or len(active) != r.get(wss + "_num_active_channel", len(active))
    ):
        raise ValueError("通道集合或数量错误")
    pin, pout, target, tilt = map(
        float,
        [
            a["input_power"],
            a["output_power"],
            a["target_gain"],
            a.get("target_gain_tilt", 0),
        ],
    )
    if not all(np.isfinite([pin, pout, target, tilt])):
        raise ValueError("功率或增益无效")
    ins, outs = r[ik], r[ok]
    x = np.array([(ins[str(i)], outs[str(i)]) for i in active], dtype=float)
    if not np.isfinite(x).all():
        raise ValueError("活动通道非有限值")
    y = np.full((95, 2), np.nan, dtype="f4")
    y[np.array(active) - 1] = x
    return (
        (
            str(r["open_channel_type"]),
            r.get("attenuation_setting"),
            r.get("repeat_index"),
            len(active),
            "x" + format(sum(1 << (i - 1) for i in active), "024x"),
            pin,
            pout,
            a.get("control_mode", ""),
            tilt,
        ),
        target,
        y,
    )


@dataclass
class Study:
    df: pd.DataFrame
    spec: np.ndarray
    audit: pd.DataFrame

    def save(self, path):
        np.savez_compressed(
            path,
            spec=self.spec,
            data=self.df.to_csv(index=False).encode(),
            audit=self.audit.to_csv(index=False).encode(),
        )

    @staticmethod
    def load(path):
        with np.load(path, allow_pickle=False) as z:

            def read(k):
                return pd.read_csv(io.BytesIO(z[k].item()))

            return Study(read("data"), z["spec"], read("audit"))

    def gain(self, idx):
        s = self.spec[idx]
        return np.round(s[..., 1].astype(float) - s[..., 0], 5)


def ingest(path, progress=lambda *_: None):
    rows, blocks, audit, seen = [], [], [], set()
    for num, (name, raw, full) in enumerate(files(path), 1):
        progress(num, name)
        sha = hashlib.sha256(raw).hexdigest()
        msg = []
        block = []
        total = 0
        try:
            if sha in seen:
                raise ValueError("重复文件，已跳过")
            data = orjson.loads(raw)
            meta = data["measurement_setup"]
            typ = meta["roadm_dut_edfa_module"]
            if typ not in KEYS:
                raise ValueError(typ)
            site = meta["roadm_dut"]
            if isinstance(site, dict):
                site = (
                    site["name"]
                    .upper()
                    .replace("RDM", "ROADM")
                    .replace(".", "_")
                    .replace("-", "_")
                )
            dt = datetime.strptime(meta["date"], "%Y.%m.%d.%H.%M.%S")
            phase = (
                "retest"
                if "remeasurement" in Path(full).parts
                or (dt.year, dt.month) in [(2022, 12), (2023, 1)]
                else "initial"
            )
            fam = Path(full).parent.name
            if fam not in FAMILIES:
                fam = "custom"
            if not np.array_equal(meta["roadm_wss_channel_freq_center_list"], GHZ):
                raise ValueError("频率轴与 COSMOS 95 通道不符")
            total = len(data["measurement_data"])
            seen.add(sha)
            for j, r in enumerate(data["measurement_data"], 1):
                try:
                    values, target, y = parse(r, typ)
                    rows.append(
                        (
                            name,
                            j,
                            typ,
                            site,
                            dt.isoformat(),
                            phase,
                            target,
                            fam,
                            *values,
                        )
                    )
                    block.append(y)
                except (
                    ValueError,
                    TypeError,
                    KeyError,
                    IndexError,
                    OverflowError,
                ) as e:
                    msg.append(f"{j} {e}")
        except (KeyError, TypeError, ValueError) as e:
            msg.append(str(e))
        if block:
            blocks.append(np.stack(block))
        audit.append(
            (name, sha, total, len(block), total - len(block), " | ".join(msg[:5]))
        )
    if not rows:
        raise ValueError("无可用单机测量记录。" + str([a[-1] for a in audit[:3]]))
    d = pd.DataFrame(rows, columns=COLS)
    d["id"] = d.index
    d["device"] = (
        d.module
        + " / "
        + d.site.str.replace("ROADM", "R").str.replace("_BED", "").str.replace("_", "-")
    )
    d["gain"] = (d.pout - d.pin).round(6)
    d["error"] = (d.gain - d.target).round(6)
    d["abs_error"] = d.error.abs()
    d["power_bin"] = np.floor(d.pin / 2).astype(int) * 2
    d["load_bin"] = pd.cut(
        d.channels,
        [0, 1, 2, 10, 30, 60, 94, 95],
        labels=["01", "02", "03–10", "11–30", "31–60", "61–94", "95"],
    ).astype(str)
    s = Study(
        d,
        np.concatenate(blocks),
        pd.DataFrame(
            audit, columns=["source", "sha256", "total", "valid", "excluded", "issues"]
        ),
    )
    for start in range(0, len(d), 10000):
        ids = d.index[start : start + 10000]
        g = s.gain(ids)
        d.loc[ids, "flat"] = (np.nanmax(g, axis=1) - np.nanmin(g, axis=1)).round(5)
        d.loc[ids, "spectral_mean"] = np.nanmean(g, axis=1).round(6)
        d.loc[ids, "min_channel"] = np.nanargmin(g, axis=1) + 1
        d.loc[ids, "max_channel"] = np.nanargmax(g, axis=1) + 1
    d.loc[d.channels == 1, "flat"] = np.nan
    d["spectral_error"] = (d.spectral_mean - d.target).round(6)
    d["suspect"] = (d.gain < 0) | (d.pout == -50)
    return s
