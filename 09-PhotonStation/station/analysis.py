import math
import random
import statistics as st
from itertools import combinations, product

from .physics import overlap, shrink


def design(p, seed=2026):
    # A synthetic post-cure shift model with paired factor interactions.
    rng = random.Random(seed)
    order = list(product((-1, 1), repeat=3)) * 4
    rng.shuffle(order)
    rows = []
    for n, (a, b, c) in enumerate(order, 1):
        center = min(1.65, max(-1.65, p["offset"]))
        dx, dy = shrink(center + 0.35 * a, 0.25 * c, 65 + 10 * b, rng)
        loss = -10 * math.log10(overlap((dx, dy, 0), p["w"], p["nm"]))
        rows.append(
            dict(
                n=n,
                A=a,
                B=b,
                C=c,
                x_um=center + 0.35 * a,
                cure_C=65 + 10 * b,
                y_um=0.25 * c,
                loss_dB=loss,
            )
        )
    effects = {}
    for count in (1, 2, 3):
        for cols in combinations("ABC", count):
            effects["".join(cols)] = 2 * st.mean(
                math.prod(r[k] for k in cols) * r["loss_dB"] for r in rows
            )
    return rows, effects


def spc(records):
    data = [r for r in records if r["attempt"] == 1 and r["status"] in ("PASS", "FAIL")]
    if not data:
        return {}
    x = [r["metrics"]["power"] for r in data]
    mr = [abs(a - b) for a, b in zip(x, x[1:])]
    p = data[0]["plan"]
    if any(
        (r["product"], r["lot"], r["plan"]) != (data[0]["product"], data[0]["lot"], p)
        for r in data
    ):
        raise ValueError("必须使用相同批次、产品和参数")
    out = dict(
        values=x,
        mr=mr,
        ids=[r["id"] for r in data],
        sn=[r["sn"] for r in data],
        passed=sum(r["status"] == "PASS" for r in data),
        low=p["low"],
        high=p["high"],
    )
    if len(x) < 20:
        return out
    center = st.mean(x[:20])
    meanrange = st.mean(mr[:19])
    sigma = meanrange / 1.128
    if sigma <= 1e-12:
        return out
    ucl, lcl = center + 3 * sigma, center - 3 * sigma
    flags = [i for i, v in enumerate(x) if v < lcl or v > ucl]
    jumps = [i for i, v in enumerate(mr, 1) if v > 3.267 * meanrange]
    baseline_unstable = any(i < 20 for i in flags) or any(i < 20 for i in jumps)
    stable = not (flags or jumps)
    cp = None if baseline_unstable else (p["high"] - p["low"]) / (6 * sigma)
    cpk = None if baseline_unstable else min(p["high"] - center, center - p["low"]) / (3 * sigma)
    out.update(
        center=center,
        ucl=ucl,
        lcl=lcl,
        meanrange=meanrange,
        mr_limit=3.267 * meanrange,
        flags=flags,
        jumps=jumps,
        sigma=sigma,
        stable=stable,
        baseline_stable=not baseline_unstable,
        cp=cp,
        cpk=cpk,
    )
    return out
