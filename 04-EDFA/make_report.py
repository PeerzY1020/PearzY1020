"""Render the reviewed report for the pinned COSMOS release only."""
from pathlib import Path
import pandas as pd
from html import escape
def read(name):
    return pd.read_csv('results/'+name+'.csv')
devices=read('drift_devices')
conditions=read('settings')
band=read('drift_channels')
pairs=read('pairs')
assert len(pairs)==18351 and len(devices)==16 and devices.n.sum()==18351
def table(head,rows):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+escape(x)+'</th>' for x in head.split())+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+escape(str(x))+'</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def num(x):
    return '—' if pd.isna(x) else f'{x:.3f}'
def name(x):
    return x.replace('booster','功放').replace('preamp','前放')
def chart():
    a=band[band.device=='preamp / R5-CO1'].sort_values('nm')
    assert len(a)==95
    def x(n):return 54+(n-1529)/38*790
    def y(v):return 57-v*305
    svg=['<svg viewBox="0 0 880 278" role="img" aria-label="R5-CO1 前放各波长增益变化均值，单位 dB">']
    for v in [0.1,0,-.1,-.2,-.3,-.4,-.5,-.6]:
        svg.append(f'<path stroke="#eaecef" d="M54 {y(v)}h790"/><text x="39" y="{y(v)+4}" text-anchor="end">{v:.1f}</text>')
    for n in range(1530,1567,5):
        svg.append(f'<text x="{x(n)}" y="266" text-anchor="middle">{n}</text>')
    svg.append(f'<rect fill="#df8139" opacity=".14" x="{x(1541.95)}" y="20" width="52" height="219"/>')
    svg.append('<polyline fill="none" stroke="#3a6a9b" stroke-width="2.2" points="'+' '.join(f'{x(r.nm)},{y(r.mean)}' for r in a.itertuples())+'"/>')
    for r in a.itertuples():
        fill='#df8139' if 57<=r.channel<=62 else '#3a6a9b'
        svg.append(f'<circle cx="{x(r.nm)}" cy="{y(r.mean)}" r="3.6" stroke="white" fill="{fill}"><title>CH {r.channel}　{r.nm:.2f} nm　{r.n} 对　均值 {r.mean:+.3f} dB　中位数 {r.median:+.2f} dB</title></circle>')
    return ''.join(svg)+'</svg>'

doc="""<!doctype html><html lang="zh-Hans"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>COSMOS EDFA 性能与复测分析</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#F6F7F9;font:400 15px/1.75 'Microsoft YaHei UI','PingFang SC','Noto Sans SC',sans-serif;color:#111827;line-break:strict;-webkit-font-smoothing:antialiased}
main{max-width:1080px;margin:24px auto;background:#FFFFFF;border:1px solid rgba(17,24,39,.10);border-radius:12px;padding:36px 48px 48px}
header{background:#F6F7F9;color:#111827;padding:24px 28px;border-radius:12px;border:1px solid rgba(17,24,39,.08)}
h1{font-size:clamp(22px,3.2vw,30px);line-height:1.3;margin:8px 0 12px;font-weight:600;text-wrap:balance;letter-spacing:0}
small{color:#3A6A9B;font:600 12px Consolas,ui-monospace,monospace;letter-spacing:.06em}
h2{margin:32px 0 12px;font-size:19px;line-height:1.4;font-weight:600;text-wrap:balance;color:#111827}
p{color:#4B5563}strong,a{color:#3A6A9B;font-weight:600}a{text-decoration:none}a:hover{text-decoration:underline;color:#2C537A}
figure{margin:20px 0;border:1px solid rgba(17,24,39,.10);padding:16px 20px;border-radius:12px;background:#FFFFFF}
figcaption,footer,.note{color:#6B7280;font-size:13px}
svg{width:100%;font:12px Consolas,ui-monospace,monospace;fill:#6B7280}circle:hover{stroke:#DF8139;stroke-width:3}
.scroll{overflow:auto;border:1px solid rgba(17,24,39,.08);border-radius:8px}
table{font-variant-numeric:tabular-nums;border-collapse:collapse;font-size:13.5px;width:100%;white-space:nowrap}
td,th{text-align:right;padding:10px 12px;border-bottom:1px solid rgba(17,24,39,.07)}
td:not(:first-child){font-family:Consolas,ui-monospace,monospace}
th{color:#6B7280;background:#F6F7F9;font-size:12px;font-weight:500}
td:first-child,th:first-child{text-align:left;color:#111827;font-weight:500;position:sticky;left:0}
td:first-child{background:#FFFFFF}th:first-child{color:#6B7280}
tbody tr:last-child td{border-bottom:0}
tbody tr:hover td{background:#EEF3F8}
footer{margin-top:32px;border-top:1px solid rgba(17,24,39,.10);padding-top:16px;overflow-wrap:anywhere}
.scope{display:flex;flex-wrap:wrap;gap:8px 16px;color:#4B5563;font:500 13px Consolas,ui-monospace,monospace}
.scope span{white-space:nowrap;padding:2px 8px;background:#FFFFFF;border:1px solid rgba(17,24,39,.08);border-radius:4px}
@media print{main{padding:0;margin:0;border:0}body{font-size:11pt;background:#fff}figure,tr{break-inside:avoid}th{background:#f3f4f6;color:#111}h2{break-after:avoid}td,th{font-size:9pt;padding:4px}header{background:#fff;padding:0;border:0}.scroll{overflow:visible;border:0}}
@media screen and (max-width:760px){main{padding:20px 16px;margin:0;border:0;border-radius:0}header{padding:16px}h1{font-size:22px}h2{font-size:18px;margin-top:24px}figure{margin:16px 0;padding:12px}figure svg{width:100%;display:block;margin:12px 0;overflow:visible}figure svg text{font-size:20px}figure svg polyline{stroke-width:3}h2 span{white-space:nowrap}td,th{padding:8px}}
@media(max-width:580px){.scope{display:grid;grid-template-columns:1fr 1fr;gap:6px;font-size:12px}figure svg text{font-size:24px}figure svg text:nth-of-type(even){display:none}figure svg circle{r:4px}}
</style><main><header><small>COSMOS / EDFA 实验数据分析</small><h1>光放大器性能与复测分析</h1><div class="scope"><span>16 台放大器</span><span>95 个波长通道</span><span>252,640 条测量</span><span>18,351 对可比记录</span></div></header>
<h2>先复查前置放大器 <span>R5-CO1</span> 的 <span>57–62 号通道</span></h2>
<p>在这台前放的 1,085 对可比记录中，总增益变化中位数仅为 <strong>+0.010 dB</strong>，而每条记录的已开启通道平均增益（下称谱均）变化中位数为 <strong>−0.233 dB</strong>。只看总功率会漏掉一段连续的波长变化。57–62 号通道约对应 1542.14–1544.13 nm，增益变化中位数介于 −0.5 和 −0.4 dB 之间。以 58 号通道为例，248 对记录的中位数为 −0.5 dB。</p>
<figure><strong>R5-CO1 前放各通道增益变化均值（dB）</strong>"""+chart()+"""<figcaption>横轴为波长（nm）。橙色标出 57–62 号通道。鼠标悬停可查看样本数、均值和中位数。每个点只统计两期都开启该通道的配对。各点的加载组合和样本数可能不同。</figcaption></figure>
<p>这台前放的配对覆盖率为 34.36%。建议先在相同的输入功率和光谱下重测上述通道及两侧相邻通道，并核对测试光路、通道监测器校准和系统配置。两期记录无法区分这些因素与器件本身的变化，不能直接推断设备老化。</p>
<h2>初测性能随增益档位和加载条件变化</h2><p>光电探测器（PD）的总增益等于输出总功率减输入总功率，减去目标增益后得到偏差。光通道监测器（OCM）按通道计算输出与输入功率之差。平坦度取开启通道增益的最大值减最小值，单通道留空。两种仪表的功率读数分辨率分别为 0.01 和 0.1 dB。</p>"""
doc+=table('类型 目标/dB 有效记录 PD偏差中位数 绝对偏差P95 多通道数 平坦度中位数 平坦度P95',
    [[name(r.module),r.target,f'{r.n:,}',f'{r.median:.2f}',f'{r.abs_p95:.2f}',f'{r.flat_n:,}',f'{r.flat_median:.2f}',f'{r.flat_p95:.2f}'] for r in conditions.itertuples()])
doc+="""<p class="note">增益相关量均以 dB 计。P95 为第 95 百分位数。表中按记录加权，不同通道数下的峰谷差不能直接作为设备排名。</p>
<p><strong>设备一致性。</strong>在 18 dB 固定加载集内，按相同通道集合、加载方式、衰减和重复序号比较同类设备，要求输入功率差不超过 0.20 dB。功放和前放分别得到 1,347 和 3,392 次两两比较，总增益绝对差中位数分别为 0.03 和 0.01 dB，P95 分别为 0.30 和 0.13 dB。同一记录可能参与多次设备间比较。</p>
<p><strong>通道加载。</strong>在 18 dB 档，功放、前放的单通道总增益偏差中位数分别为 2.12、0.95 dB，满载时分别为 0.02、0.01 dB。宽带光电探测器（PD）测得的输出总功率同时包含全 C 波段的放大自发辐射（ASE）噪声功率，单通道低总输入时 ASE 占比显著抬高，是宽带总增益正偏于 OCM 单通道信号增益的重要物理原因；同时输入功率也随加载变化，不能把差异全部归于通道数。</p>
<p><strong>输入功率。</strong>固定设备、目标增益和已开启通道集合，在固定加载集内对每个衰减档取中位数，再比较实测输入功率的高低两端，保留跨度至少 1 dB 的组合。在 18 dB 档，功放和前放的输入功率跨度中位数分别为 4.00 和 4.08 dB，总增益偏差的变化中位数分别为 −0.280 和 −0.105 dB。</p>
<h2>两期比较覆盖 13 台设备</h2>
<p>以 50,528 条 18 dB 初测记录为分母。两期的设备、目标增益、控制模式、倾斜、加载集、加载方式、通道集合、衰减和重复序号必须唯一对应。32 条初测记录未通过唯一对应检查，另有 32,145 对实测输入功率差超过 0.20 dB，余下 <strong>18,351 对，覆盖率 36.32%</strong>。按文件时间戳计算，间隔为 123.684–322.605 天，中位数 273.205 天。</p>
<p>变化量按复测减初测计算。总增益绝对变化的 P95 为 0.060 dB，谱均绝对变化的 P95 为 0.222 dB。功放和前放单通道总增益绝对变化 P95 分别为 0.10 和 0.12 dB，满载时分别为 0.020 和 0.026 dB。</p>"""
doc+=table('设备 配对数 覆盖率 PD变化中位数 PD绝对变化P95 谱均变化中位数 谱均绝对变化P95',
    [[name(r.device),f'{r.n:,}',f'{r.coverage:.2%}',num(r.median),num(r.abs_p95),num(r.channel_median),num(r.channel_abs_p95)] for r in devices.itertuples()])
doc+="""<p class="note">单位为 dB。每台设备有 3,158 条初测记录。横线表示没有合格配对。</p>
<p>功放 R5-CO1 和 R6-CO1 的谱均变化中位数分别为 −0.225 和 +0.233 dB，覆盖率仅为 9.97% 和 5.19%。建议补测未覆盖的工况。前放 R2-LG1、R4-CO1、R6-CO1 的输入功率差最小值分别为 0.84、0.84、1.03 dB，三台均无法估计同等输入下的变化。</p>
<p>将输入功率容差从 0.10 放宽到 0.20、0.30 dB，可用记录从 10,534 对增加至 18,351、24,703 对。容差会改变入选工况。0.20 dB 是本项目的比较条件，不能作为设备验收标准。</p>
<h2>数据范围与质量核查</h2><p>本项目对 COSMOS 公开实验数据做二次分析。8 台 Lumentum ROADM-20 各含一台功放和一台前放。320 份单机 JSON 包含 202,112 条初测和 50,528 条复测记录，未纳入多跨段链路或 2026 竞赛数据。每台每档的 fix、extraLow、random 和 extraRandom 分别有 550、568、1,100 和 940 条，合计 3,158 条。仓库说明写作 3,168 条，统计采用实际文件行数。</p>
<p>功放 15 dB 档共有 48 条输出总功率固定为 −50 dBm 的记录，总增益为负，开启通道的增益仍为正。明细保留这 48 条以供核查，初测汇总排除这些记录。现有数据不足以认定异常读数的原因。</p>
<footer>数据与字段定义来自 <a href="https://github.com/functions-lab/COSMOS-EDFA-Dataset/tree/06339a7e50ddfd48a04f6de558eecb6e1a964786">functions-lab/COSMOS-EDFA-Dataset</a>，版本 06339a7e50ddfd48a04f6de558eecb6e1a964786。上游已在 2023 年修订 R5 和 R6 的设备标签，分析沿用该版本标识。可在 results 目录查阅 sources.csv、settings.csv、consistency.csv、sweeps.csv、drift_channels.csv、pairs.csv 和 unmatched.csv。</footer></main></html>"""
Path('分析报告.html').write_text(doc,encoding='utf-8')

