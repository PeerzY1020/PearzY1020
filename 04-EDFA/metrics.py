from engine import Study, LIMITS, TOL, GHZ, NM
import numpy as np
import pandas as pd
from pathlib import Path
import warnings

MATCH = [
    "device",
    "target",
    "family",
    "loading",
    "mask",
    "mode",
    "tilt",
    "attenuation",
    "repeat",
]


def match(d, tol=TOL):
    """Reject ambiguous keys instead of arbitrarily matching repeats."""
    base = d[d.target.eq(18)]
    cols = MATCH + ["id", "pin", "gain", "date", "spectral_mean", "suspect"]
    x, y = [base.loc[base.phase.eq(p), cols].copy() for p in ("initial", "retest")]
    bad = pd.concat(
        [a[a.duplicated(MATCH, keep=False)][MATCH] for a in (x, y)]
    ).drop_duplicates()

    def clean(a):
        if bad.empty:
            return a
        return a.merge(bad.assign(dup=True), on=MATCH, how="left").loc[
            lambda b: b.dup.isna(), cols
        ]

    pair = clean(x).merge(clean(y), on=MATCH, suffixes=("", "_2"), validate="1:1")
    elapsed = pd.to_datetime(pair.date_2) - pd.to_datetime(pair.date)
    pair["days"] = (elapsed / pd.Timedelta(days=1)).round(3)
    pair["dpin"] = (pair.pin_2 - pair.pin).round(6)
    pair["drift"] = (pair.gain_2 - pair.gain).round(6)
    pair["spectrum_delta"] = (pair.spectral_mean_2 - pair.spectral_mean).round(6)
    pair["reason"] = np.select(
        [pair.suspect | pair.suspect_2, ~(elapsed > pd.Timedelta(0)), pair.dpin.abs() > tol],
        ["PD 读数可疑", "时间顺序异常", "输入功率差超限"],
        default="已配对",
    )
    return pair


def linked(d, p):
    a = d.copy()
    a["reason"] = np.where(a.target.eq(18), "缺少对应工况或键不唯一", "非 18 dB")
    for k in ["id", "id_2"]:
        other = "id_2" if k == "id" else "id"
        a.loc[p[k], "reason"] = p.reason.values
        ok = p[p.reason == "已配对"]
        for col in ("days", "dpin", "drift", "spectrum_delta", "partner"):
            a.loc[ok[k], col] = ok[other if col == "partner" else col].values
    a["abs_drift"] = a.drift.abs()
    a["abs_spectral_delta"] = a.spectrum_delta.abs()
    return a


def flag(a, limits=LIMITS):
    f = np.full(len(a), "", dtype=object)
    for cond, name in [
        (a.suspect, "PD 读数"),
        (~a.suspect & (a.abs_error > limits[0]), "总增益"),
        (a.flat > limits[1], "平坦度"),
        (a.abs_drift > limits[2], "复测变化"),
    ]:
        f[cond.values] += name + " / "
    return pd.Series(f, index=a.index).str.rstrip(" /")


def channels(s, a):
    # Caller supplies the initial rows only for drift statistics.
    keys = {"channel": np.arange(1, 96), "GHz": GHZ, "nm": NM}
    values = []
    for start in range(0, len(a), 10000):
        b = a.iloc[start : start + 10000]
        if "partner" in b and b.partner.notna().all():
            v = s.gain(b.partner.astype(int).values) - s.gain(b.index)
        else:
            v = s.gain(b.index) - b.target.values[:, None]
        values.append(v.astype("f4"))
    if not values:
        return pd.DataFrame(keys)
    g = np.concatenate(values)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        keys.update(
            n=np.isfinite(g).sum(0),
            mean=np.nanmean(g, axis=0, dtype=float),
            median=np.nanmedian(g, axis=0),
            abs_p95=np.nanpercentile(np.abs(g), 95, axis=0),
        )
    return pd.DataFrame(keys).astype({"median": float, "abs_p95": float}).round(6)


def summarize(a, keys, drift=False):
    if drift:
        stats = {
            "n": ("id", "size"),
            "mean": ("drift", "mean"),
            "median": ("drift", "median"),
            "abs_p95": ("abs_drift", lambda x: x.quantile(0.95)),
            "channel_median": ("spectrum_delta", "median"),
            "channel_abs_p95": ("abs_spectral_delta", lambda x: x.quantile(0.95)),
            "days_min": ("days", "min"),
            "days_max": ("days", "max"),
            "masks": ("mask", "nunique"),
        }
    else:
        stats = {
            "n": ("id", "size"),
            "mean": ("error", "mean"),
            "median": ("error", "median"),
            "abs_p95": ("abs_error", lambda x: x.quantile(0.95)),
            "channel_median": ("spectral_error", "median"),
            "flat_n": ("flat", "count"),
            "flat_median": ("flat", "median"),
            "flat_p95": ("flat", lambda x: x.quantile(0.95)),
        }
    return a.groupby(keys, dropna=False).agg(**stats).reset_index().round(6)


def sensitivity(p):
    out = []
    for t in [0.05, 0.1, 0.2, 0.3, 0.5]:
        b = p[(p.dpin.abs() <= t) & ~p.suspect & ~p.suspect_2 & p.reason.ne("时间顺序异常")]
        c = (
            b.groupby("device")
            .agg(
                n=("id", "size"),
                median=("drift", "median"),
                abs_p95=("drift", lambda x: x.abs().quantile(0.95)),
                channel_median=("spectrum_delta", "median"),
                channel_abs_p95=("spectrum_delta", lambda x: x.abs().quantile(0.95)),
            )
            .reset_index()
        )
        c = p[["device"]].drop_duplicates().merge(c, on="device", how="left")
        c["n"] = c.n.fillna(0).astype(int)
        out.append(c.assign(tolerance=t))
    return pd.concat(out).round(6)


def _safe_csv_cell(v):
    if isinstance(v, str) and v and v[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def emit(df, path):
    out = df.copy()
    for col in out.select_dtypes(include=["object", "string"]).columns:
        out[col] = out[col].map(_safe_csv_cell)
    out.to_csv(path, index=False, encoding="utf-8-sig", float_format="%.10g")


def report(s, out):
    out = Path(out)
    out.mkdir(exist_ok=True, parents=True)

    def save(df, name):
        emit(df, out / (name + ".csv"))

    p = match(s.df)
    d = linked(s.df, p)
    d["flags"] = flag(d)
    initial = d[(d.phase == "initial") & ~d.suspect]
    b = initial[initial.partner.notna()]
    save(s.audit, "sources")
    save(d, "records")
    save(d[d.suspect], "suspect")
    save(p, "candidates")
    save(p[p.reason == "已配对"], "pairs")
    save(d[(d.target == 18) & d.partner.isna()], "unmatched")
    save(sensitivity(p), "sensitivity")
    for keys, name in [
        (["device", "target"], "devices"),
        (["module", "target"], "settings"),
        (["module", "target", "power_bin", "load_bin"], "conditions"),
        (["module", "target", "loading"], "patterns"),
        (["module", "target", "load_bin"], "loads"),
        (["module", "target", "power_bin"], "power"),
    ]:
        save(summarize(initial, keys), name)
    drift = summarize(b, ["device"], True)
    counts = initial[initial.target == 18].groupby("device").size().rename("initial_n")
    drift = counts.reset_index().merge(drift, how="left", on="device")
    drift["n"] = drift.n.fillna(0).astype(int)
    drift["coverage"] = drift.n / drift.initial_n
    save(drift, "drift_devices")
    for key in ["power_bin", "load_bin", "family", "loading"]:
        save(summarize(b, ["module", key], True), "drift_" + key)
    save(summarize(b, ["device", "family"], True), "drift_device_family")
    for frame, group, name in [
        (initial, ["device", "target"], "channels"),
        (b, ["device"], "drift_channels"),
        (b, ["module"], "drift_band"),
    ]:
        pieces = []
        for vals, g in frame.groupby(group):
            pieces.append(
                channels(s, g if frame is b else g.drop(columns="partner")).assign(
                    **dict(zip(group, vals))
                )
            )
        if pieces:
            save(pd.concat(pieces), name)
    # Restrict device comparisons to common channel masks with near-equal input power.
    ref = initial[initial.family.eq("fix")]
    key = [
        "module",
        "target",
        "mask",
        "loading",
        "attenuation",
        "repeat",
        "tilt",
        "mode",
    ]
    cmp = (
        ref.groupby(key)
        .agg(
            n=("device", "nunique"),
            pin_span=("pin", lambda v: v.max() - v.min()),
            error_span=("error", lambda v: v.max() - v.min()),
            spectral_span=("spectral_error", lambda v: v.max() - v.min()),
        )
        .reset_index()
    )
    save(cmp, "consistency_all")
    # All pairwise device comparisons at the same nominal setting; enforce power tolerance.
    small = ref[key + ["device", "pin", "error", "spectral_error"]]
    cross = small.merge(small, on=key, suffixes=("", "_2"))
    cross = cross[
        (cross.device < cross.device_2)
        & ((cross.pin - cross.pin_2).abs().round(6) <= TOL)
    ].copy()
    cross["gap"] = (cross.error - cross.error_2).abs()
    cross["spectral_gap"] = (cross.spectral_error - cross.spectral_error_2).abs()
    save(
        cross.groupby(["module", "target", "device", "device_2"])
        .agg(
            n=("gap", "size"),
            median_abs_gap=("gap", "median"),
            p95_abs_gap=("gap", lambda v: v.quantile(0.95)),
            median_abs_spectral_gap=("spectral_gap", "median"),
        )
        .reset_index(),
        "consistency",
    )
    save(
        cross.groupby(["module", "target"])
        .agg(
            n=("gap", "size"),
            median_abs_gap=("gap", "median"),
            p95_abs_gap=("gap", lambda v: v.quantile(0.95)),
            median_abs_spectral_gap=("spectral_gap", "median"),
        )
        .reset_index(),
        "consistency_summary",
    )
    # Within device and mask, compare endpoints of fixed attenuation sweeps.
    fixed = (
        ref.groupby(["device", "module", "target", "mask", "channels", "attenuation"])[
            ["pin", "error", "spectral_error"]
        ]
        .median()
        .reset_index()
    )
    k = ["device", "module", "target", "mask", "channels"]
    g = fixed.sort_values("pin").groupby(k)
    diff = (
        (g.last() - g.first())
        .reset_index()
        .rename(
            columns={
                "attenuation": "delta_attenuation",
                "pin": "delta_pin",
                "error": "delta_error",
                "spectral_error": "delta_spectrum",
            }
        )
    )
    save(diff[diff.delta_pin >= 1], "sweeps")
    print(
        drift.to_string(index=False),
        p.reason.value_counts(),
        d.reason.value_counts(),
        sep="\n",
    )


if __name__ == "__main__":
    report(Study.load("study.npz"), "results")
