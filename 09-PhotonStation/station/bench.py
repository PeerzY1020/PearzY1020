import math
import random
from contextlib import ExitStack
from pathlib import Path

import pyvisa

from .physics import encode, overlap, shrink


class Bench(ExitStack):
    def __init__(self, record):
        super().__init__()
        self.r = record
        self.p = record["plan"]
        self.f = record["mode"]
        rand = random.Random(record["seed"])
        self.target = [rand.uniform(-v, v) for v in (9, 9, 38)]
        self.ith = rand.gauss(13, 0.28) + 0.065 * (self.p["temp"] - 25)
        self.eff = rand.gauss(0.149, 0.0025) - 0.00052 * (self.p["temp"] - 25)
        self.rand = rand
        self.eta = 0
        self.inst = {}
        self.i = 0

    def connect(self):
        rm = pyvisa.ResourceManager(
            str(Path(__file__).with_name("devices.yaml")) + "@sim"
        )
        self.callback(rm.close)
        for i, k in enumerate(("XYZ", "OPM", "SMU", "DDM"), 1):
            d = rm.open_resource(
                f"GPIB0::{i}::INSTR",
                timeout=600,
                read_termination="\n",
                write_termination="\n",
            )
            self.inst[k] = d
            self.callback(d.close)
            if self.ask(k, "*IDN?").split(",")[1] != k:
                raise RuntimeError("仪器身份错误")
        self.source(0)

    def ask(self, k, cmd):
        v = self.inst[k].query(cmd)
        self.r["scpi"].append(dict(device=k, cmd=cmd, response=v))
        return v

    def write(self, k, cmd):
        self.inst[k].write(cmd)
        self.r["scpi"].append(dict(device=k, cmd=cmd, response=""))

    def source(self, i):
        if not 0 <= i <= 40:
            raise ValueError("电流越界")
        self.write("SMU", f"SOUR:CURR {i / 1000:.7f}")
        self.i = float(self.ask("SMU", "SOUR:CURR?")) * 1000
        if not math.isclose(self.i, i, abs_tol=1e-6):
            raise RuntimeError("电流回读异常")

    def meter(self, mw):
        self.write("OPM", f"SIM:POW {mw / 1000:.12f}")
        v = 1000 * float(self.ask("OPM", "MEAS:POW?"))
        if not math.isfinite(v) or v < 0:
            raise ValueError("无效光功率")
        return v

    def move(self, xyz):
        if any(abs(a) > b for a, b in zip(xyz, (12, 12, 60))):
            raise ValueError("平台行程越界")
        self.write("XYZ", "MOVE " + ",".join(map(str, xyz)))
        x, y, z = map(float, self.ask("XYZ", "POS?").split(","))
        if self.f == "timeout" and len(self.r["trace"]) == 8:
            raise TimeoutError("光功率计超时（注入）")
        self.delta = [a - b for a, b in zip((x, y, z), self.target)]
        self.eta = overlap(self.delta, self.p["w"], self.p["nm"])
        return self.meter(
            0 if self.f == "dark" else self.eta * 10 ** (self.rand.gauss(0, 0.002) / 10)
        )

    def cure(self):
        dx, dy = shrink(self.p["offset"], self.p["yoff"], self.p["cure"], self.rand)
        self.delta[0] += dx + (1.65 if self.f == "shift" else 0)
        self.delta[1] += dy
        self.eta = overlap(self.delta, self.p["w"], self.p["nm"])
        return self.meter(self.eta)

    def measure(self, i):
        self.source(i)
        if self.f == "gap" and self.i >= 16:
            raise RuntimeError("扫描中断，源表采样缺失")
        voltage = 1.08 * (1 - math.exp(-self.i / 1.5)) + 0.011 * self.i
        self.write("SMU", f"SIM:VOLT {voltage:.7f}")
        v = float(self.ask("SMU", "MEAS:VOLT?"))
        power = 0.0003 * self.i + self.eff * max(self.i - self.ith, 0)
        power *= self.eta * (0.60 if self.f == "weak" else 1.0)
        p = self.meter(max(0, power + self.rand.gauss(0, 0.001)))
        return dict(mA=round(self.i, 5), V=v, mW=p)

    def diagnostic(self, p):
        frame = encode(
            self.p["temp"], 3.05 if self.f == "vcc" else 3.30, self.i, p, p * 0.1
        )
        self.write("DDM", "SIM:FRAME " + frame.hex())
        return bytes.fromhex(self.ask("DDM", "READ:A2?"))
