import json
import math
import re
from pathlib import Path

import yaml

ITEMS = {
    "tx": ("发射光功率", "dBm"),
    "rx": ("接收光功率", "dBm"),
    "vcc": ("工作电压", "V"),
    "bias": ("激光器偏置电流", "mA"),
    "temp": ("模块温度", "°C"),
    "sens": ("接收灵敏度", "dBm"),
}
RANGES = {
    "voltage": (3.0, 3.6),
    "temperature": (-20, 80),
    "attenuation": (0, 18),
    "target_ber": (1e-12, 1e-5),
    "step_db": (0.1, 1.0),
    "timeout_ms": (50, 5000),
    "retries": (0, 5),
}
SCENARIOS = {
    "normal": "正常测试",
    "low": "发射光功率过低",
    "disconnect": "功率计连接失败",
    "empty": "功率计持续空读",
    "recover": "首次空读后恢复",
    "timeout": "功率计超时",
    "unit": "功率单位错误",
    "edge": "发射功率恰好达下限",
    "abort": "第 3 项后中断",
    "weak": "接收灵敏度不足",
}


def ident(value):
    return isinstance(value, str) and re.fullmatch(
        r"[A-Za-z0-9\u4e00-\u9fff][A-Za-z0-9_+.\-\u4e00-\u9fff]{0,47}", value
    )


def validate(p):
    if not isinstance(p, dict) or set(p) != {"model", "revision", "limits", *RANGES}:
        raise ValueError("方案字段不完整或有未知字段，请对照示例方案")
    if not ident(p["model"]) or not ident(p["revision"]):
        raise ValueError("型号或版本号无效")
    for k, (a, b) in RANGES.items():
        x = p[k]
        if (
            type(x) not in (float, int)
            or not a <= x <= b
            or (k in ("retries", "timeout_ms") and type(x) != int)
        ):
            raise ValueError(f"{k} 必须在 {a} 至 {b} 之间，超时与重试须为整数")
    if not isinstance(p["limits"], dict) or set(p["limits"]) != set(ITEMS):
        raise ValueError("必须且只能配置六个测试项")
    for k, (name, unit) in ITEMS.items():
        d = p["limits"][k]
        if (
            not isinstance(d, dict)
            or set(d) != {"min", "max", "unit"}
            or d["unit"] != unit
        ):
            raise ValueError(f"{name} 字段或单位错误，要求 {unit}")
        a, b = d["min"], d["max"]
        for x in (a, b):
            if x is not None and (
                type(x) not in (float, int)
                or not math.isfinite(x)
                or abs(x) > 1000
                or round(x, 4) != x
            ):
                raise ValueError(f"{name} 限值须为有限数，最多四位小数，绝对值 ≤ 1000")
        if (a is None and b is None) or (None not in (a, b) and a > b):
            raise ValueError(f"{name} 上下限无效")
    return p


def keyed(rows):
    result = {}
    for k, v in rows:
        if k in result:
            raise ValueError(f"重复字段 {k}")
        result[k] = v
    return result


class Strict(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        return keyed(self.construct_pairs(node, deep=deep))


def load_plan(path):
    path = Path(path)
    if path.stat().st_size > 1024 * 1024:
        raise ValueError("方案文件过大")
    ext = path.suffix.lower()
    if ext == ".xlsx":
        from openpyxl import load_workbook

        book = load_workbook(path, read_only=True)
        try:
            def trim_rows(ws):
                out = []
                for row in ws.values:
                    r = list(row)
                    while r and r[-1] is None:
                        r.pop()
                    if r:
                        out.append(tuple(r))
                return out

            try:
                params = trim_rows(book["settings"])
                limits = trim_rows(book["limits"])
            except KeyError as exc:
                raise ValueError(f"Excel 缺少工作表 {exc}") from None
            if not params or not limits or params[0] != ("key", "value") or limits[0] != (
                "item",
                "min",
                "max",
                "unit",
            ):
                raise ValueError("Excel 表头不匹配")
            if any(len(r) != 2 for r in params[1:]) or any(len(r) != 4 for r in limits[1:]):
                raise ValueError("Excel 列数不匹配")
            p = keyed(params[1:])
            if "limits" in p:
                raise ValueError("settings 中不可配置 limits")
            p["limits"] = keyed(
                (k, dict(min=a, max=b, unit=u)) for k, a, b, u in limits[1:]
            )
        finally:
            book.close()
    elif ext == ".json":
        p = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=keyed)
    elif ext in (".yaml", ".yml"):
        p = yaml.load(path.read_text(encoding="utf-8-sig"), Loader=Strict)
    else:
        raise ValueError("请使用 JSON、YAML 或 Excel (.xlsx)")
    return validate(p)


def judge(v, limit):
    if not math.isfinite(v):
        raise ValueError("测试读数必须是有限数")
    a, b = limit["min"], limit["max"]
    if a is not None and v < a:
        return "FAIL", f"{v:g} < 下限 {a:g} {limit['unit']}"
    if b is not None and v > b:
        return "FAIL", f"{v:g} > 上限 {b:g} {limit['unit']}"
    return "PASS", ""
