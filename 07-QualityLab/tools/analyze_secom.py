"""Screen SECOM features by label with missingness-aware univariate statistics."""
import csv
import json
import warnings
import zipfile
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "input" / "external" / "secom"
OUT = ROOT / "input" / "external"


def bh_adjust(pvalues):
    p = np.asarray(pvalues, dtype=float)
    order = np.argsort(p)
    ranked = p[order] * len(p) / np.arange(1, len(p) + 1)
    adjusted = np.minimum.accumulate(ranked[::-1])[::-1]
    result = np.empty_like(adjusted)
    result[order] = np.clip(adjusted, 0, 1)
    return result


def load_data():
    if not (DATA / "secom.data").exists():
        DATA.mkdir(parents=True, exist_ok=True)
        root_resolved = DATA.resolve()
        with zipfile.ZipFile(OUT / "secom.zip") as archive:
            for member in archive.infolist():
                target = (DATA / member.filename).resolve()
                if root_resolved != target and root_resolved not in target.parents:
                    raise ValueError(f"Unsafe zip member path: {member.filename}")
            archive.extractall(DATA)
    X = np.loadtxt(DATA / "secom.data", dtype=float)
    y = np.loadtxt(DATA / "secom_labels.data", usecols=0, dtype=int)
    if X.ndim != 2 or X.shape != (len(y), 590):
        raise ValueError(f"Unexpected SECOM shape {X.shape} with {len(y)} labels")
    if set(np.unique(y)) != {-1, 1}:
        raise ValueError("Expected SECOM labels -1 and 1")
    return X, y


# UCI SECOM, https://archive.ics.uci.edu/dataset/179/secom
PASS, FAIL = -1, 1

def screen(X, y):
    fail, passed = y == FAIL, y == PASS
    rows = []
    for j in range(X.shape[1]):
        col = X[:, j]
        a, b = col[fail], col[passed]
        a, b = a[np.isfinite(a)], b[np.isfinite(b)]
        missing_fail = int(np.count_nonzero(~np.isfinite(col[fail])))
        missing_pass = int(np.count_nonzero(~np.isfinite(col[passed])))
        if len(a) < 2 or len(b) < 2:
            mean_a = mean_b = sd_a = sd_b = effect = 0.0
            p = 1.0
        else:
            mean_a, mean_b = float(a.mean()), float(b.mean())
            sd_a, sd_b = float(a.std(ddof=1)), float(b.std(ddof=1))
            pooled = np.sqrt(((len(a)-1)*sd_a**2 + (len(b)-1)*sd_b**2) / (len(a)+len(b)-2))
            effect = float((mean_a-mean_b)/pooled) if pooled > 0 else 0.0
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                p = float(stats.ttest_ind(a, b, equal_var=False).pvalue)
            if not np.isfinite(p):
                p = 1.0
        _, missing_p = stats.fisher_exact([
            [missing_fail, int(fail.sum())-missing_fail],
            [missing_pass, int(passed.sum())-missing_pass],
        ])
        rows.append({
            "feature": j + 1,
            "valid_count": len(a) + len(b),
            "missing_count": missing_fail + missing_pass,
            "missing_rate": (missing_fail + missing_pass) / len(y),
            "fail_mean": mean_a,
            "pass_mean": mean_b,
            "fail_minus_pass": mean_a - mean_b,
            "pooled_effect_size": effect,
            "welch_p": p,
            "missingness_p": float(missing_p),
        })
    q = bh_adjust([r["welch_p"] for r in rows])
    mq = bh_adjust([r["missingness_p"] for r in rows])
    for r, qv, mqv in zip(rows, q, mq, strict=True):
        r["welch_q"] = float(qv)
        r["missingness_q"] = float(mqv)
    return rows


def analyze():
    X, y = load_data()
    rows = screen(X, y)
    fields = list(rows[0])
    with (OUT / "secom_feature_screen.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: (r["welch_q"], r["feature"])))
    eligible = [r for r in rows if r["welch_q"] < 0.05 and r["missing_rate"] <= 0.5]
    top = sorted(eligible, key=lambda r: (-abs(r["pooled_effect_size"]), r["welch_q"]))[:10]
    summary = {
        "source": "UCI SECOM",
        "rows": int(len(y)),
        "features": int(X.shape[1]),
        "labels": {"fail_1": int(np.count_nonzero(y == FAIL)), "pass_-1": int(np.count_nonzero(y == PASS))},
        "missing_cells": int(np.count_nonzero(~np.isfinite(X))),
        "missing_rate": float(np.mean(~np.isfinite(X))),
        "welch_q_below_0_05": int(sum(r["welch_q"] < .05 for r in rows)),
        "missingness_q_below_0_05": int(sum(r["missingness_q"] < .05 for r in rows)),
        "top_effect_features": [
            {k: r[k] for k in ("feature", "missing_rate", "fail_minus_pass", "pooled_effect_size", "welch_q", "missingness_q")}
            for r in top
        ],
    }
    (OUT / "secom_screen_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: summary[k] for k in ("rows", "features", "labels", "missing_rate", "welch_q_below_0_05", "missingness_q_below_0_05")}, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    analyze()

