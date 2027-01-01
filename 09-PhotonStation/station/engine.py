import json
import math
import re
import zlib
from datetime import datetime

from .bench import Bench
from .physics import ddm, fit, seek, tolerance

MODES = dict(
    normal="正常样品",
    weak="发光效率低",
    shift="固化偏移",
    vcc="供电欠压",
    dark="无光信号",
    timeout="功率计超时",
    gap="源表缺测",
)
DEFAULT = dict(
    nm=1310,
    w=4.6,
    temp=25.0,
    step=1.0,
    offset=0.0,
    yoff=0.0,
    cure=65.0,
    loss=0.2,
    low=3.4,
    high=4.6,
    ith_max=18.0,
)
PLANS = {"SMF-1310": DEFAULT, "SMF-1550": dict(DEFAULT, nm=1550, w=5.2)}
BOUNDS = dict(
    w=(3, 8),
    temp=(10, 65),
    step=(0.25, 2),
    offset=(-2, 2),
    yoff=(-0.5, 0.5),
    cure=(55, 75),
    loss=(0.01, 2),
    low=(0, 6),
    high=(0.01, 6.5),
    ith_max=(8, 30),
)
METRICS = dict(
    loss=("固化损耗", "dB"),
    power=("光功率", "mW"),
    ith=("阈值电流", "mA"),
    slope=("斜率效率", "W/A"),
    voltage=("正向电压", "V"),
    temp=("模块温度", "°C"),
    vcc=("供电电压", "V"),
    bias=("偏置电流", "mA"),
    tx=("发送功率", "mW"),
    rx=("接收功率", "mW"),
)


def spec(p):
    return dict(
        loss=(0, p["loss"]),
        power=(p["low"], p["high"]),
        ith=(8, p["ith_max"]),
        slope=(0.11, 0.19),
        voltage=(1.35, 1.7),
        temp=(0, 70),
        vcc=(3.135, 3.465),
        bias=(39, 41),
        tx=(p["low"], p["high"]),
        rx=(0.2, 0.6),
    )


def validate(plan):
    if plan["nm"] not in (1310, 1550) or plan["step"] not in (0.25, 0.5, 1, 2):
        raise ValueError("波长或步长错误")
    for k, (a, b) in BOUNDS.items():
        if not a <= plan[k] <= b:
            raise ValueError(f"{k} 超出范围")
    if plan["low"] >= plan["high"] or plan["ith_max"] < 8:
        raise ValueError("请检查功率上下限和阈值电流上限")


def stamp():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


class Cancel(Exception):
    pass


def run(
    sn,
    lot,
    product,
    plan,
    mode="normal",
    emit=lambda *a: None,
    stop=lambda: False,
    attempt=1,
):
    validate(plan)
    for name in (sn, lot, product):
        if not re.fullmatch(r"[\w][\w.-]{0,39}", name):
            raise ValueError("编号需以字母、汉字或数字开头，限 40 字符，可用 - 和 .")
    if mode not in MODES:
        raise ValueError("未知场景")
    p = plan.copy()
    r = dict(
        start=stamp(),
        sn=sn,
        lot=lot,
        product=product,
        plan=p,
        mode=mode,
        attempt=attempt,
        backend="PyVISA-sim",
        version="1.0",
        seed=zlib.crc32(f"{product}/{sn}".encode()),
        status="ERROR",
        reason="",
        trace=[],
        liv=[],
        metrics={},
        checks=[],
        events=[],
        scpi=[],
    )
    m = r["metrics"]

    def event(stage):
        r["events"].append(dict(time=stamp(), stage=stage))
        emit("stage", stage)

    def guard():
        if stop():
            raise Cancel

    def probe(pos, phase):
        guard()
        value = b.move(pos)
        row = dict(
            n=len(r["trace"]) + 1, phase=phase, x=pos[0], y=pos[1], z=pos[2], mW=value
        )
        r["trace"].append(row)
        emit("trace", row)
        return value

    try:
        event("连接仪器")
        with Bench(r) as b:
            try:
                guard()
                b.connect()
                event("自动耦合")
                pos, signal = seek(probe)
                guard()
                m.update(x=pos[0], y=pos[1], z=pos[2], peak=signal)
                event("固化复测")
                m["loss"] = -10 * math.log10(max(b.cure(), 1e-12))
                m["dx"], m["dz"] = tolerance(p["w"], p["nm"], p["loss"])
                emit("metrics", m.copy())
                event("L-I-V 扫描")
                for j in range(round(40 / p["step"]) + 1):
                    guard()
                    row = b.measure(j * p["step"])
                    r["liv"].append(row)
                    emit("liv", row)
                guard()
                m.update(
                    fit(r["liv"]),
                    power=row["mW"],
                    voltage=row["V"],
                    dbm=10 * math.log10(max(row["mW"], 1e-12)),
                )
                event("DDM 解析")
                raw = b.diagnostic(m["power"])
                r["A2_96_105"] = raw.hex(" ").upper()
                m.update(ddm(raw))
                guard()
                event("规格判定")
                for k, (lo, hi) in spec(p).items():
                    label, unit = METRICS[k]
                    r["checks"].append(
                        dict(
                            key=k,
                            name=label,
                            value=m[k],
                            unit=unit,
                            low=lo,
                            high=hi,
                            result="PASS" if lo <= m[k] <= hi else "FAIL",
                        )
                    )
                fails = [c["name"] for c in r["checks"] if c["result"] == "FAIL"]
                r.update(
                    status="FAIL" if fails else "PASS",
                    reason="、".join(fails) + "超限" if fails else "全部 10 项通过",
                )
            finally:
                if "SMU" in b.inst:
                    b.source(0)
                    r["zero_verified"] = b.i == 0
    except Cancel:
        r.update(status="STOP", reason="操作员中止")
    except Exception as e:
        r.update(status="ERROR", reason=f"{type(e).__name__} · {e}")
    event(r["status"])
    r["end"] = stamp()
    return r


def key(p):
    return json.dumps(p, sort_keys=True, ensure_ascii=False)
