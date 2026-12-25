# EDFA 光放大器性能分析系统

## 直接运行

打开 dist/EDFA/EDFA.exe。便携包请先完整解压，保留同目录的 study.npz 和 _internal。程序在本机离线分析 COSMOS 公开实验数据，运行时不需要 Python、MCP 或仪器。分析报告.html 可直接用浏览器打开。

## 三分钟演示

1. 打开“设备对比”，默认显示 18 dB 初测。点选设备查看各波长的偏差，双击查看明细。图中 B 表示功放，P 表示前放，C 和 L 分别表示 CO1 和 LG1。
2. 在“工况分析”切换为“按通道数”，比较单通道和 95 路满载。切回“按输入功率”查看各 2 dBm 区间。功率与加载会共同变化，配套的 sweeps.csv 按同设备和通道组合对照输入功率。
3. 在“复测稳定性”选择“前置放大器”和 R5-CO1。导出通道，检查 58 号通道的 248 对记录。换成 R4-CO1，覆盖率为零，双击可查未配对原因。
4. 点“重置”，进入“测量明细”，选 15 dB 初测和“PD 读数可疑”。48 条记录的总输出均为 −50 dBm。点击表头排序，点“导出表格”保存当前筛选结果。点“导出通道”保存选中记录的输入、输出与增益谱。

分析设置的默认复查条件为总增益绝对偏差大于 0.50 dB、平坦度大于 1.20 dB 或总增益绝对变化大于 0.20 dB。总增益为负或总输出等于 −50 dBm 另作可疑读数处理。默认阈值用于演示筛查，不能代替设备规格。设置仅在当前进程有效。

## 导入与复现

“导入文件”可选随项目保存的 cosmos.zip、单机测量 JSON 或本程序生成的 study.npz。也可通过“导入目录”选择包含 dataset 和 misc 的完整上游仓库。目录批量读取 edfa_meas_*.json，排除 live_comp_data_new。保持原始目录结构可识别加载集和复测批次。单独导入文件时，2022 年 12 月和 2023 年 1 月按本数据集的复测日期识别。程序仅针对 COSMOS 单机格式和 95 路频率轴。导入替换当前窗口的数据，重启恢复随附缓存。

数据来自 [COSMOS EDFA Dataset](https://github.com/functions-lab/COSMOS-EDFA-Dataset/tree/06339a7e50ddfd48a04f6de558eecb6e1a964786)。原始 ZIP 保留在项目根目录，data 只展开上游代码和说明。sources.csv 中的 SHA-256 对应 ZIP 内各 JSON 原始字节。若数据包缺失，可从该提交下载 ZIP 并命名为 cosmos.zip。以下命令在项目根目录用 PowerShell 7 执行。已有环境可从第三行开始。重新计算会更新本目录的缓存和 results 表。

~~~powershell
uv venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
$py = '.venv/Scripts/python.exe'
& $py -X utf8 build_cache.py cosmos.zip
& $py -X utf8 metrics.py
& $py -X utf8 make_report.py
& $py -X utf8 -m pytest -q test_edfa.py
& $py -X utf8 main.py
~~~

make_report.py 的文字结论和测试基准针对上述提交。导入其他批次时请使用程序内的实时结果。重建 Windows 版可执行 package.ps1，运行前关闭该目录的旧版程序。该脚本会重建 dist/EDFA 并执行离线自检。

## 输出与计量

| results 下的文件 | 内容 |
|---|---|
| sources.csv、records.csv、suspect.csv | 来源校验、所有记录、可疑读数。id 从 0 开始，row 为源文件 measurement_data 中从 1 开始的序号 |
| settings.csv、devices.csv、channels.csv | 各档位、各设备和逐通道初测偏差统计。通道按 JSON 键取值，1 对应 191.35 THz，95 对应 196.05 THz |
| loads.csv、patterns.csv、power.csv、conditions.csv、sweeps.csv | 加载路数、加载方式、功率、交叉分组、固定组合的高低输入对照 |
| consistency.csv、consistency_summary.csv | 同类型设备在相同固定加载条件下的两两差值。consistency_all.csv 另列所有设备的原始跨度，未限制实测功率差 |
| candidates.csv、pairs.csv、unmatched.csv | 唯一候选、合格配对、两侧未配对记录。用 id 和 id_2 回查初测和复测。两侧各 32,177 条未匹配 |
| drift_devices.csv、drift_channels.csv、drift_band.csv | 设备、设备内逐通道、同类型逐通道的变化。其他 drift 表按加载集、方式、通道数和功率分组 |
| sensitivity.csv | 不同输入功率容差下的配对覆盖和变化统计 |

pin、pout 为 PD 总输入和总输出（dBm）。gain、error、flat 为总增益、目标偏差和多通道峰谷差（dB）。mask 的最低位代表通道 1。drift 为总增益变化，spectrum_delta 为已开通道增益算术平均值的变化。两者均取复测减初测。abs_p95 先取绝对值再算第 95 百分位数。channel_median 在设备汇总中为每条记录的通道平均偏差或其两期变化的中位数。空值表示不适用或没有可比记录。所有统计按记录计数，重复采样不等于独立设备样本。

## 界面验收

通过 GitHub 的 [com55/pyside6-mcp](https://github.com/com55/pyside6-mcp/tree/b517b3b518a8969770d9dff8065ebf59e9eab1f5) 接入本项目的独立测试环境。运行以下命令会启动临时 stdio 服务，用 Qt 离屏模式依次点击四页并保存截图到 checks，随后关闭测试程序。未修改全局 MCP 配置。

~~~powershell
& .mcp-env/Scripts/python.exe -X utf8 mcp_check.py
~~~

已有检查记录见 checks/tests.log、checks/mcp.log、checks/exe.log、checks/archive.log。
