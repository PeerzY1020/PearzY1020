import threading
from collections import deque

import pyvisa

from .bench import Bench, Equipment, Incomplete
from .plan import ITEMS, judge
from .store import now

STATUS = {
    "PASS": "通过",
    "FAIL": "产品不合格",
    "ERROR": "设备异常",
    "INCOMPLETE": "测试未完成",
    "RUNNING": "测试中",
}


class Sequence:
    """Only a completed ordered scan may enter a product disposition."""

    def __init__(self):
        self.state = "READY"
        self.remaining = deque(["CONNECT", "CONFIGURE", *ITEMS, "CLASSIFY"])

    def enter(self, state):
        if not self.remaining or state != self.remaining[0]:
            raise RuntimeError(f"非法测试步骤 {self.state} → {state}")
        self.state = self.remaining.popleft()

    def finish(self, status):
        if self.state in {"PASS", "FAIL", "ERROR", "INCOMPLETE"}:
            raise RuntimeError(f"测试已结束：{self.state}")
        if status not in {"ERROR", "INCOMPLETE"} and (
            self.state != "CLASSIFY" or status not in {"PASS", "FAIL"}
        ):
            raise RuntimeError(f"未完成全部测试，禁止判定 {status}")
        self.remaining.clear()
        self.state = status


def run(store, rid, plan, sn, scenario, stop=None, emit=lambda k, v: None, speed=1):
    stop = stop or threading.Event()

    def log(msg):
        stamp = now()
        store.write("INSERT INTO logs VALUES(?,?,?)", (rid, stamp, msg))
        emit("log", (stamp, msg))

    def wait(t):
        if stop.wait(t * speed):
            raise Incomplete("操作员停止测试")

    def sample(row):
        store.write("INSERT INTO samples VALUES(?,?,?,?,?)", (rid, *row))
        emit("sample", row)

    sequence = Sequence()
    failures = []
    status, reason = "INCOMPLETE", ""
    bench = Bench(plan, scenario, log, wait)
    phase = "初始化"
    try:
        with bench:
            phase = "设备自检"
            emit("phase", phase)
            log(f"#{rid}  {sn}  ·  {plan['model']} / {plan['revision']}")
            sequence.enter("CONNECT")
            bench.connect()
            emit("online", True)
            sequence.enter("CONFIGURE")
            bench.configure(sn)
            for i, (key, (name, unit)) in enumerate(ITEMS.items()):
                sequence.enter(key)
                phase = name
                emit("item", key)
                wait(0.4)
                value = bench.sweep(sample) if key == "sens" else bench.measure(key)
                limit = plan["limits"][key]
                result, why = judge(value, limit)
                if why:
                    failures.append(name + " " + why)
                row = (rid, key, limit["min"], value, limit["max"], unit, result, why)
                store.write("INSERT INTO results VALUES(?,?,?,?,?,?,?,?)", row)
                emit("result", row)
                log(f"{name}   {value:g} {unit}   {result}   {why}")
                if i == 2 and scenario == "abort":
                    raise Incomplete("模拟工位中断")
                wait(0)
        sequence.enter("CLASSIFY")
        status = "FAIL" if failures else "PASS"
        reason = " / ".join(failures)
    except (Equipment, pyvisa.errors.Error) as e:
        status = "ERROR"
        reason = f"{phase} · {e}"
    except Incomplete as e:
        reason = f"{phase} · {e}"
    except Exception as e:
        reason = f"{phase} · 软件异常 {type(e).__name__} {e}"
    try:
        sequence.finish(status)
    except Exception as e:
        status = "ERROR"
        reason = f"{reason} / 状态机收尾异常 {e}".strip(" /")
    try:
        store.finish(rid, status, reason, bench.trace)
    except Exception as e:
        try:
            store.write(
                "UPDATE runs SET finished=datetime('now','localtime'),status=?,reason=? WHERE id=? AND status='RUNNING'",
                ("ERROR", f"写回终态失败 {e}", rid),
            )
        except Exception:
            pass
        raise
    log(f"{STATUS[status]}   {reason}")
    emit("done", (status, reason))
    return status, reason
