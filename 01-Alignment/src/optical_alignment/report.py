from __future__ import annotations

import csv
import html
import json
from pathlib import Path

from .experiment import result_to_dict, summarize
from .model import TrialResult


def write_csv(path: Path, results: list[TrialResult]) -> None:
    fields = [
        "algorithm",
        "trial_id",
        "success",
        "final_power_dbm",
        "loss_db",
        "samples",
        "time_ms",
        "limit_events",
        "invalid_measurements",
        "final_position",
        "optimum_position",
        "failure_reason",
        "ideal_final_power_dbm",
        "peak_measured_dbm",
        "initial_position",
        "noise_db",
        "backlash_mm",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for item in results:
            row = result_to_dict(item)
            row["final_position"] = json.dumps(
                row["final_position"], ensure_ascii=False
            )
            row["optimum_position"] = json.dumps(
                row["optimum_position"], ensure_ascii=False
            )
            writer.writerow({key: row[key] for key in fields})


def write_json(path: Path, results: list[TrialResult], metadata: dict) -> None:
    payload = {
        "metadata": metadata,
        "summary": summarize(results),
        "results": [result_to_dict(item) for item in results],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _bar_chart(summary, key, title, unit, scale=1):
    maximum = (
        1 if key == "success_rate" else max((r[key] for r in summary), default=1) or 1
    )
    entries = []
    for row in summary:
        value = row[key]
        length = min(100, max(0, value / maximum * 100))
        entries.append(
            f'<div class="item"><span>{html.escape(row["algorithm"])}</span>'
            f'<b>{value * scale:,.2f}{unit}</b><div class="track"><i style="width:{length:.4f}%"></i></div></div>'
        )
    return f"<article><h2>{title}</h2>{''.join(entries)}</article>"


def _trajectory_svg(result):
    if not result or not result.trajectory:
        return "<p>没有可展示的轨迹。</p>"

    def xy(point):
        return 185 + point[0] * 100, 175 - point[1] * 100

    path = " ".join("{:.2f},{:.2f}".format(*xy(point)) for point in result.trajectory)
    x, y = xy(result.optimum_position)
    grid = "".join(
        f'<path d="M{185 + i * 50} 25v300 M35 {175 + i * 50}h300"/>'
        for i in range(-3, 4)
    )
    return f"""<svg viewBox="0 0 365 360" role="img" aria-label="XY 搜索轨迹，单位毫米">
        <g stroke="var(--line)">{grid}</g>
        <g fill="currentColor" font-size="12"><text x="22" y="345">−1.5</text><text x="180" y="345">0</text>
        <text x="322" y="345">1.5</text><text x="5" y="30">1.5</text><text x="1" y="327">−1.5</text>
        <text x="181" y="359">X</text><text x="7" y="177">Y</text></g>
        <polyline points="{path}" fill="none" stroke="var(--accent)" opacity=".8" stroke-width="1.2"/>
        <circle cx="{x:.2f}" cy="{y:.2f}" r="5" fill="var(--amber)" stroke="var(--bg)" stroke-width="2"/></svg>"""


REPORT_LAYOUT = """
@media screen{
 main{padding:32px 0 48px}
 header{padding-bottom:24px}
 h1,h2,h3{font-weight:600;margin-block:0 12px}
 section{padding:24px 0}
 .pair{gap:24px}
 th,td{padding:12px 16px}
 .scroll{border-radius:8px}
}
@media screen and (max-width:850px){
 main{width:auto;padding:24px 16px}
 section{padding:16px 0}
 .pair{gap:16px}
 td{padding:8px 0}
 h2{font-size:18px}
}
"""

STYLE = """
:root{--bg:#fff;--ink:#2c313a;--dim:#616a76;--line:#e9e9ea;--accent:#3a6a9b;--amber:#ac651e;--panel:#f4f5f7}
*{box-sizing:border-box}
body{font:16px/1.72 Figtree,'Microsoft YaHei UI',sans-serif;font-variant-numeric:tabular-nums;
background:var(--bg);color:var(--ink);margin:0}
main{width:min(1120px,92%);margin:auto;padding:42px 0}
h1,h2,p{margin:0 0 12px}
h1{font-size:clamp(22px,3.5vw,34px);text-wrap:balance;line-height:1.3}h2{font-size:20px}
p{color:var(--dim);max-width:940px}strong{color:var(--accent)}
section{padding:26px 0;border-top:1px solid var(--line)}
header{padding-bottom:20px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:clamp(24px,6vw,94px)}
.item{display:grid;grid-template-columns:1fr auto;gap:6px;padding:7px 0}
.track{grid-column:span 2;background:var(--line);height:7px;border-radius:3px}
i{display:block;height:100%;background:var(--accent);border-radius:3px}
article+article i{background:#526973}
table{width:100%;white-space:nowrap;border-collapse:separate;border-spacing:0}
th,td{padding:11px 14px;text-align:right;border-bottom:1px solid var(--line)}
th{color:var(--dim);font-size:14px;background:var(--panel)}
td:first-child,th:first-child{position:sticky;left:0;text-align:left;background:var(--panel)}
tbody tr:hover td{background:var(--line)}
.scroll{overflow:auto;scrollbar-color:var(--dim) var(--panel)}
svg{width:min(100%,414px);justify-self:center}
.trace{align-items:center}
@media(max-width:760px){main{padding:24px 0;width:91%}.pair{grid-template-columns:1fr;gap:20px}
body{font-size:15px}td,th{padding:9px 10px}section{padding:20px 0}}
@media screen and (max-width:850px){
.scroll{overflow:visible}table,tbody,tr{display:block}
thead{position:absolute;clip-path:inset(50%);height:1px;width:1px;overflow:hidden}
tr{margin-bottom:20px}td,td:first-child{position:static;display:flex;justify-content:space-between;
align-items:baseline;gap:10px;flex-wrap:wrap;white-space:normal}
td:before{content:attr(data-label);font-size:14px;color:var(--dim)}
td:first-child{font-weight:600}
}
@media print{:root{--ink:#101417;--dim:#324148;--line:#abb6ba;--bg:white;--panel:#f0f3f4;--accent:#3a6a9b;--amber:#a05a00}
main{width:100%;padding:0}body,th,td{font-size:10pt}td,th{padding:5px}section,article{break-inside:avoid}
*{print-color-adjust:exact}.scroll{overflow:visible}.pair{grid-template-columns:1fr 1fr}}
"""


def write_html(path: Path, results: list[TrialResult], metadata: dict) -> None:
    summary = summarize(results)
    sample = next(
        (r for r in results if r.algorithm == "粗精两级搜索"),
        results[0] if results else None,
    )
    headers = [
        "算法",
        "平均采样次数",
        "平均损失 / dB",
        "寻峰成功率",
        "平均模拟耗时 / ms",
        "P95 采样次数",
    ]

    def table(titles, records):
        head = "".join(f"<th>{html.escape(title)}</th>" for title in titles)
        body = "".join(
            "<tr>"
            + "".join(
                f'<td data-label="{html.escape(title)}">{html.escape(str(cell))}</td>'
                for title, cell in zip(titles, row, strict=True)
            )
            + "</tr>"
            for row in records
        )
        return f'<div class="scroll" tabindex="0"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

    overall = table(
        headers,
        [
            [
                row["algorithm"],
                f"{row['average_samples']:.2f}",
                f"{row['average_loss_db']:.4f}",
                f"{row['success_rate']:.2%}",
                f"{row['average_time_ms']:.2f}",
                f"{row['p95_samples']:.0f}",
            ]
            for row in summary
        ],
    )
    algorithms = [row["algorithm"] for row in summary]
    conditions = []
    for noise, backlash in sorted({(r.noise_db, r.backlash_mm) for r in results}):
        entries = [
            r for r in results if (r.noise_db, r.backlash_mm) == (noise, backlash)
        ]
        cells = [f"{noise:.3f}", f"{backlash:.3f}"]
        for name in algorithms:
            group = [r for r in entries if r.algorithm == name]
            passed = sum(r.success for r in group)
            cells.append(
                f"{passed} / {len(group)}  ({passed / len(group):.1%})"
                if group
                else "—"
            )
        conditions.append(cells)
    breakdown = table(["噪声 / dB", "回差 / mm", *algorithms], conditions)
    by_name = {r["algorithm"]: r for r in summary}
    baseline = by_name.get("全局网格扫描")
    coarse = by_name.get("粗精两级搜索")
    acceptance = ""
    if baseline and coarse and baseline["average_samples"]:
        reduction = 1 - coarse["average_samples"] / baseline["average_samples"]
        passed = (
            coarse["trials"] >= 1000
            and coarse["success_rate"] >= 0.95
            and reduction > 0
        )
        acceptance = f"""<p>粗精两级搜索{"达标" if passed else "未达标"}，成功率为 <strong>{coarse["success_rate"]:.2%}</strong>，
        平均采样次数比固定网格{"减少" if reduction >= 0 else "增加"} <strong>{abs(reduction):.2%}</strong>。</p>"""
    count = len({r.trial_id for r in results})
    threshold = float(metadata.get("success_loss_db", 0.2))
    assets = Path(__file__).parent
    font = (assets / "font.css").read_text(encoding="utf8")
    license_text = (assets / "OFL.txt").read_text(encoding="utf8")
    html_text = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>光纤自动耦合 · 三维高斯仿真基准报告</title>
<style>/* {license_text} */{font}{STYLE}{REPORT_LAYOUT}</style></head>
<body><main><header><h1 class="ts-title">光纤自动耦合 · 算法基准报告</h1>
<p>Python 三维高斯仿真，共 {count:,} 组、{len(results):,} 次搜索。每组算法使用相同的初始位置和光场。统计不含 Zemax 与 LabVIEW 联调记录。</p>
{acceptance}</header>
<section class="pair">{_bar_chart(summary, "success_rate", "寻峰成功率", "%", 100)}
{_bar_chart(summary, "average_samples", "平均采样次数", " 次")}</section>
<section><h2>算法对比</h2>{overall}</section>
<section><h2>分工况成功率</h2><p>各格依次列出成功次数、总次数和成功率。每 9 组轮换三档噪声与三档回差的全部组合。</p>{breakdown}</section>
<section class="pair trace"><article><h2>示例搜索轨迹</h2>
<p>{html.escape(sample.algorithm) if sample else ""}。青线表示平台的 XY 轨迹，单位为 mm。橙点标出理论最优位置的投影，算法在搜索时无法读取该坐标。</p>
<p>固定网格为 17 × 17 × 9。粗精搜索先测 5 × 5 × 5 个位置，再缩小范围做三轮局部扫描。</p></article>{_trajectory_svg(sample)}</section>
<section><h2>验收口径</h2><p>最终理论功率与峰值功率相差不超过 {threshold:g} dB，且没有采样、回位或预算故障，才计为成功。项目第一阶段自定目标为至少 1,000 组、成功率不低于 95%，平均采样次数少于全局网格扫描。该目标不代表企业量产标准。</p>
<p>模拟时间按各轴移动距离累加，每毫米 5 ms，每次读数 8 ms。每次读数漂移 0.0002 dB，独立中断概率 0.6%。</p></section>
</main></body></html>"""
    path.write_text(html_text, encoding="utf-8")
