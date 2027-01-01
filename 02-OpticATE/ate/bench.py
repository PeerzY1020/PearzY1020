"""VISA transport and deterministic simulated optical loopback."""

import hashlib
import math
import random
from contextlib import ExitStack
from pathlib import Path

import pyvisa

NAMES = {
    "OPM": "光功率计",
    "VOA": "可调光衰减器",
    "PSU": "直流电源",
    "TEC": "温控设备",
    "DMM": "数字万用表",
    "BERT": "误码仪",
}
ADDRESSES = {k: f"GPIB0::{i}::INSTR" for i, k in enumerate(NAMES, 1)}


class Equipment(Exception):
    pass


class Incomplete(Exception):
    pass


class Bench(ExitStack):
    def __init__(self, plan, scenario, log, wait):
        super().__init__()
        self.p, self.fault, self.log, self.wait = plan, scenario, log, wait
        self.devices = {}
        self.trace = []
        self.first = True

    def connect(self):
        self.rm = pyvisa.ResourceManager(
            str(Path(__file__).with_name("devices.yaml")) + "@sim"
        )
        self.callback(self.rm.close)
        for key, address in ADDRESSES.items():
            self.wait(0)
            if self.fault == "disconnect" and key == "OPM":
                address = "GPIB0::19::INSTR"
            if address not in self.rm.list_resources():
                raise Equipment(f"{NAMES[key]}连接失败 · 未找到 {address}")
            d = self.rm.open_resource(
                address,
                timeout=self.p["timeout_ms"],
                read_termination="\n",
                write_termination="\n",
            )
            self.callback(d.close)
            self.devices[key] = d
            actual = self.ask(key, "*IDN?")
            if not actual.startswith(f"OpticATE,{key},"):
                raise Equipment(f"{address} 身份校验失败")
        self.log("6 台虚拟仪器已通过 *IDN? 校验")

    def write(self, k, cmd):
        self.trace.append((k, cmd, ""))
        self.devices[k].write(cmd)

    def ask(self, k, cmd):
        self.trace.append((k, cmd, "…"))
        reply = self.devices[k].query(cmd).strip()
        self.trace[-1] = (k, cmd, reply)
        return reply

    def read(self, k, ch, unit, value=None):
        source = value is None
        if not source:
            self.write(k, f"SIM:{ch} {value}")
        cmd = ("SOUR:" if source else "MEAS:") + ch + "?"
        retries = self.p["retries"]
        for attempt in range(retries + 1):
            self.wait(0)
            try:
                if k == "OPM" and self.fault == "timeout":
                    # *CLS has no reply, exercising the actual VISA timeout path.
                    raw = self.ask(k, "*CLS")
                else:
                    raw = self.ask(k, cmd)
                if k == "OPM" and ch == "TX":
                    if self.fault == "empty" or (
                        self.fault == "recover" and self.first
                    ):
                        raw = ""
                    if self.fault == "unit":
                        raw = raw.replace("dBm", "mW")
                    self.first = False
                    self.trace[-1] = (k, cmd, raw or "<empty>")
                if not raw:
                    raise TimeoutError("读数为空")
                fields = raw.split()
                if len(fields) != 2 or fields[1] != unit:
                    raise Equipment(f"{NAMES[k]} 单位错误，期望 {unit}，收到 {raw!r}")
                x = float(fields[0])
                if not math.isfinite(x):
                    raise ValueError(raw)
                return x
            except (TimeoutError, pyvisa.errors.VisaIOError) as exc:
                why = (
                    "读数为空"
                    if isinstance(exc, TimeoutError)
                    else (
                        "读取超时"
                        if exc.error_code == pyvisa.constants.StatusCode.error_timeout
                        else str(exc)
                    )
                )
                if attempt == retries:
                    raise Equipment(
                        f"{NAMES[k]}{why}，共尝试 {attempt + 1} 次"
                    ) from exc
                self.log(f"{NAMES[k]}{why} · 重试 {attempt + 1}/{retries}")
                self.wait(0.14)
            except ValueError as exc:
                raise Equipment(f"{NAMES[k]} 数值异常 {raw!r}") from exc

    def setpoint(self, k, ch, unit, x):
        self.write(k, f"SOUR:{ch} {x}")
        result = self.read(k, ch, unit)
        if abs(result - x) > 1e-6:
            raise Equipment(f"{k} 设定值回读不一致")
        return result

    def configure(self, sn):
        p = self.p
        v = self.setpoint("PSU", "VOLT", "V", p["voltage"])
        t = self.setpoint("TEC", "TEMP", "C", p["temperature"])
        att = self.setpoint("VOA", "ATT", "dB", p["attenuation"])
        self.model = Module(sn, p, self.fault, v, t)
        self.att = att
        self.log(f"电源 {v:g} V   温控 {t:g} °C   衰减 {att:g} dB")

    def measure(self, key):
        m = self.model
        if key == "tx":
            return self.read("OPM", "TX", "dBm", m.tx)
        if key == "rx":
            return self.read("OPM", "RX", "dBm", m.rx(self.att))
        ch, unit, x = {
            "vcc": ("VOLT", "V", m.voltage),
            "bias": ("BIAS", "mA", m.bias),
            "temp": ("TEMP", "C", m.temp),
        }[key]
        return self.read("DMM", ch, unit, x)

    def sweep(self, record):
        step = self.p["step_db"]
        last = None
        primary_error = False
        try:
            for i in range(math.floor(30 / step) + 1):
                self.wait(0.095)
                att = self.setpoint("VOA", "ATT", "dB", round(i * step, 6))
                rx = self.read("OPM", "RX", "dBm", self.model.rx(att))
                ber = self.read("BERT", "BER", "ratio", self.model.ber(rx))
                good = ber <= self.p["target_ber"]
                record((att, rx, ber, good))
                if not good:
                    if last is None:
                        raise Incomplete("扫描起点已超过 BER 门限，无法确定灵敏度")
                    self.log(f"最后达标 {last:g} dBm，下一点 {rx:g} dBm 超限")
                    return last
                last = rx
            raise Incomplete("扫描至量程末端仍未跨越 BER 门限")
        except BaseException:
            primary_error = True
            raise
        finally:
            try:
                self.write("VOA", f"SOUR:ATT {self.att}")
            except Exception as exc:
                self.log(f"VOA 衰减复位失败：{exc}")
                if not primary_error:
                    raise


class Module:
    def __init__(self, sn, p, fault, v, t):
        rng = random.Random(hashlib.sha256((p["model"] + "/" + sn).encode()).digest())
        self.voltage = round(v + rng.uniform(-0.012, 0.012), 4)
        self.temp = round(t + 3 + rng.uniform(-0.75, 0.75), 2)
        self.bias = round(24 + 0.18 * (self.temp - 28) + rng.uniform(-2, 2), 2)
        is_sr = "SR" in str(p["model"]).upper()
        base_tx = -3.0 if is_sr else -2.8
        base_knee = -12.8 if is_sr else -16.7
        self.tx = round(
            base_tx
            + rng.uniform(-0.7, 0.7)
            + 1.5 * (self.voltage - 3.3)
            - 0.018 * (self.temp - 28),
            3,
        )
        lower = p["limits"]["tx"]["min"]
        if fault in ("low", "edge") and lower is None:
            raise ValueError("tx 下限缺失，无法构造 low/edge 故障场景")
        if fault == "low":
            self.tx = round(lower - 1.2, 4)
        if fault == "edge":
            self.tx = lower
        self.knee = (
            base_knee
            + rng.uniform(-0.45, 0.45)
            + 0.034 * abs(self.temp - 28)
            + 2 * abs(self.voltage - 3.3)
        )
        if fault == "weak":
            self.knee = -9.5 if is_sr else -11.6

    def rx(self, att):
        return round(self.tx - 1 - att, 4)

    def ber(self, rx):
        return float(f"{10 ** min(-0.31, max(-15, -9 + 1.65 * (self.knee - rx))):.6g}")
