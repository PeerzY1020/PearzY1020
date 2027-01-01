"""Gaussian coupling, sensor-only feedback and segmented L-I-V fit."""

import math
import struct

import numpy as np
from scipy.optimize import least_squares


def shrink(x, y, temp, rng):
    b = (temp - 65) / 10
    return (
        0.42 + x + 0.18 * b + 0.08 * b * y / 0.25 + rng.gauss(0, 0.09),
        0.18 + y + rng.gauss(0, 0.07),
    )


def overlap(delta, w, nm):
    x, y, z = delta
    q = 1 + (z * nm / 1000 / (2 * math.pi * w * w)) ** 2
    return math.exp(-(x * x + y * y) / (w * w * q)) / q


def tolerance(w, nm, db):
    return w * math.sqrt(
        db * math.log(10) / 10
    ), 2 * math.pi * w * w * 1000 / nm * math.sqrt(10 ** (db / 10) - 1)


def seek(probe):
    # Based on the independent alignment simulation. All decisions use meter readings.
    best = -1

    def check(p, phase):
        nonlocal best, pos
        value = probe(p, phase)
        if value > best:
            best, pos = value, p

    pos = (0.0, 0.0, 0.0)
    check(pos, "起点")
    for i, y in enumerate(range(-10, 11, 5)):
        for x in range(-10, 11, 5):
            check((x if i % 2 == 0 else -x, y, 0), "粗扫")
    if best < 0.01:
        raise RuntimeError("无可靠光信号，检查光路与功率计")
    for step in (2.0, 1.0, 0.5, 0.25, 0.125):
        for _ in range(8):
            prev = pos
            for j, limit in enumerate((12, 12, 60)):
                base = list(pos)
                for sign in (-1, 1):
                    p = base.copy()
                    p[j] = min(
                        limit, max(-limit, p[j] + sign * step * (10 if j == 2 else 1))
                    )
                    check(tuple(p), "精调")
            if prev == pos:
                break
    return pos, probe(pos, "回位")


def fit(rows):
    x, y = np.array([(r["mA"], r["mW"]) for r in rows]).T
    if len(x) < 15 or not np.isfinite(y).all() or (np.diff(x) <= 0).any():
        raise ValueError("扫描数据不完整")

    def residual(v):
        b, m, sl, t = v
        return b + m * x + sl * np.maximum(0, x - t) - y

    result = least_squares(
        residual,
        [0, 0.0003, 0.15, 13],
        bounds=([-0.1, -0.01, 0, 3], [0.2, 0.02, 1, x[-1] - 4]),
    )
    _, base_m, slope, threshold = result.x
    total_slope = float(base_m + slope)
    rms = float(np.sqrt(np.mean(result.fun**2)))
    if not result.success or total_slope < 0.02 or rms > 0.025 or result.active_mask[-1]:
        raise ValueError("L-I-V 拐点不可靠")
    return dict(ith=float(threshold), slope=total_slope, rms=rms)


def ddm(raw):
    """SFF-8472 A2h[96:106], internal calibration only."""
    if len(raw) != 10:
        raise ValueError("DDM 数据长度错误")
    return dict(
        zip(
            ("temp", "vcc", "bias", "tx", "rx"),
            [
                v / s
                for v, s in zip(
                    struct.unpack(">hHHHH", raw), (256, 10000, 500, 10000, 10000)
                )
            ],
            strict=True,
        )
    )


def encode(temp, vcc, bias, tx, rx):
    scaled = [round(v * s) for v, s in zip((temp, vcc, bias, tx, rx), (256, 10000, 500, 10000, 10000))]
    clamped = [
        max(-32768, min(32767, scaled[0])),
        *(max(0, min(65535, x)) for x in scaled[1:]),
    ]
    return struct.pack(">hHHHH", *clamped)
