# 基于 Zemax 的光模块耦合光路设计与公差分析

本仓库归档 Zemax 光模块耦合光路设计与公差分析资料。先读 Report.pdf 了解结论，再打开 model/SMF1550.zmx 与同目录 POP_nominal.CFG、POP_fresnel.CFG 复现模型，原始数据与脚本见 data 和 src 目录。

![OpticStudio 1550 nm 双透镜光路](figures/00_Zemax.png)

![Zemax POP 接收面光斑](figures/01_Zemax_POP.png)

![光路采样面与 POP 校核工况](figures/01_Beam.png)

![跨波长焦移及装配相关性情境分析](figures/07_Correlation_Spectrum.png)

## 复算

首次联网用 uv 准备依赖，在 PowerShell 运行 ./replay.ps1 复算，带 -Zemax 重建模型需中文 OpticStudio 2024 R1、ZOS-API 许可与 Git，结果写入独立目录。

```powershell
./replay.ps1
./replay.ps1 -Zemax
```

| 文件 | 数据含义 |
|---|---|
| data/zemax_pop.csv | 35 组 Zemax POP 工况，receiver 为模式接收效率，total 含系统透射 |
| data/crosscheck.csv | 30 组对照，delta_pp 单位为百分点 |
| data/curves.csv、limits.csv | 单项扫描和损耗界限，空白表示区间内未达到 |
| data/wavelength.csv | 光谱、焦移与固定端面模式效率 |
| data/budget.csv、sensitivity.csv | 各项标准差与逐项去除误差的对比 |
| data/mc_summary.csv | 五组分位数和 Wilson 区间 |
| data/mc_samples.csv.gz | 10 万行标准正态样本，乘 budget 对应标准差还原，各方案损耗以 dB 记录 |
| data/spectrum_design.csv | 五个波长的固定像面 POP 复核，以及按复场模型计算的重调焦情境 |
| data/correlated_mc.csv | 接收端与发射端横向误差相关系数 -0.75 至 0.75 的 Monte Carlo 情境分析 |
| figures/07_Correlation_Spectrum.png | 色散焦移、固定像面耦合和相关性情境的结果图 |
| src/analyze.py | ABCD 近轴传输与复高斯场重叠解析模型、POP 对照和容差分析 |
| tests/test_model.py | 光束极限、输入域、向量化、POP 复核及相关 Monte Carlo 单测 |
| src/build.py、pop.py | MCP 独立实例中的 OpticStudio ZOS-API 与 POP 脚本 |

**MCP**    stdio / standalone / https://github.com/webworn/zemax-mcp-server/tree/d3a4467b6ca509e4ab82b3e3a33f6f95a6eb6e48

**Python**    3.12 / uv / Windows / Microsoft YaHei
**环境**    首次运行需联网获取依赖，-Zemax 通过项目内客户端临时调用 zemax_eval。

**POP**    S1 → S6 / Gaussian Waist / 512 × 512 / 0.32 mm / 5.2 µm / 1 W / 1550 nm。CFG 在物理光学传播分析的设置中加载。

**口径**    gx、gy 为接收轴倾斜在 X、Y 平面的方向分量。gx 对应 POP TiltAboutY。各分量标准差为假设值。

## 色散与装配相关性

`spectrum_design.csv` 与 `wavelength.csv` 中的 `MFD_um` 字段均表示模场直径，其值等于模型半径的两倍，在 1310 nm 下为 9.2 μm。

`data/spectrum_design.csv` 记录 W2–W6 五个 POP 波长工况（1310、1490、1530、1570、1610 nm），用于校核固定像面复场模型，模型与 POP 模态耦合效率最大相差 0.44 个百分点。表中 `refocused` 行给出按复场模型计算的重调焦结果，1310 nm 近轴焦移约为 −46.6 µm。

`data/correlated_mc.csv` 固定 1530 nm 设计波长、目标误差预算、30,000 个样本及随机种子 15502026，改变发射与接收端 X/Y 横移的相关系数 ρ。ρ=0 对应现有独立正态假设。通过率采用 Wilson 95% 区间，具体样本与预算见 CSV。

复核命令为 `python -X utf8 -m unittest discover -s tests -v`。完整更新分析表运行 `python -X utf8 src/analyze.py`。固定像面跨波长误差超过 0.5 个百分点时，分析会失败退出。
## 简历项目描述（仿真）

用 Zemax 与 Python 完成 1550 nm 单模耦合仿真，经 35 组工况校核 POP 模型并跑 10 万样本蒙特卡洛。共架下收紧横向、轴向与角度误差，0.5 dB 仿真通过率由 74.40% 升至 99.62%，非实测。

## 参考资料

[SIMTRUM  |  Fiber Coupled Laser Module SM, 2022 V1, p. 16](https://www.simtrum.com/upload/SIMTRUM/Lasers-Light/DPSS_Diode/CW_Pigtail_Laser_Diode%28TO_Butterfly%29/SIMTRUM_Fiber_Coupled_Laser_Module_SM_2022V1_R.pdf#page=16)

[Corning  |  SMF-28 Ultra Optical Fiber, PI-1424-AEN, p. 1](https://www.corning.com/media/worldwide/coc/documents/Fiber/product-information-sheets/PI-1424-AEN.pdf#page=1)

[Ansys Optics  |  Single-mode fiber coupling in OpticStudio, Ansys Zemax](https://optics.ansys.com/hc/ja/articles/42661682185107-OpticStudio-%E3%81%A7%E3%81%AE%E3%82%B7%E3%83%B3%E3%82%B0%E3%83%AB%E3%83%A2%E3%83%BC%E3%83%89-%E3%83%95%E3%82%A1%E3%82%A4%E3%83%90%E7%B5%90%E5%90%88)

[GitHub  |  webworn/zemax-mcp-server, d3a4467](https://github.com/webworn/zemax-mcp-server/tree/d3a4467b6ca509e4ab82b3e3a33f6f95a6eb6e48)

