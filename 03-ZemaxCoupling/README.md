# 基于 Zemax 的光模块耦合光路设计与公差分析

聚焦 1550 nm 耦合公差分析，包含 35 组 POP 仿真与 10 万次蒙特卡罗模拟。

![基于 Zemax 的光模块耦合光路设计与公差分析](figures/02_Position.png)

光路模型见 [SMF1550.zmx](model/SMF1550.zmx)，物理光学传播设置保存在同目录的 POP_nominal.CFG 和 POP_fresnel.CFG。

OpticStudio 直接导出的 1550 nm 双透镜光路截面。

![1550 nm 光路截面](figures/00_Zemax.png)

1550 nm 标称工况下接收端辐照度的 Zemax POP 截图，放大 16 倍显示，对应 20 µm × 20 µm 视野。

![Zemax POP 接收端辐照度](figures/01_Zemax_POP.png)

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
| data/mc_samples.csv.gz | 复算生成的 10 万行标准正态样本，乘 budget 对应标准差还原，各方案损耗以 dB 记录 |
| src/build.py、pop.py | MCP 独立实例中的 ZOS-API 脚本 |

**MCP**    stdio / standalone / https://github.com/webworn/zemax-mcp-server/tree/d3a4467b6ca509e4ab82b3e3a33f6f95a6eb6e48  
**Python**    3.12 / uv / Windows / Microsoft YaHei  
**环境**    首次运行需联网获取依赖，-Zemax 通过项目内客户端临时调用 zemax_eval。

**POP**    S1 → S6 / Gaussian Waist / 512 × 512 / 0.32 mm / 5.2 µm / 1 W / 1550 nm。CFG 在物理光学传播分析的设置中加载。

**口径**    gx、gy 为接收轴倾斜在 X、Y 平面的方向分量。gx 对应 POP TiltAboutY。各分量标准差为假设值。

## 公差仿真结果

用 Zemax 与 Python 完成 1550 nm 单模耦合仿真，经 35 组工况校核 POP 模型并跑 10 万样本蒙特卡罗。共架下收紧横向、轴向与角度误差，0.5 dB 仿真通过率由 74.40% 升至 99.62%，非实测。

## 参考资料

[SIMTRUM  |  Fiber Coupled Laser Module SM, 2022 V1, p. 16](https://www.simtrum.com/upload/SIMTRUM/Lasers-Light/DPSS_Diode/CW_Pigtail_Laser_Diode%28TO_Butterfly%29/SIMTRUM_Fiber_Coupled_Laser_Module_SM_2022V1_R.pdf#page=16)

[Corning  |  SMF-28 Ultra Optical Fiber, PI-1424-AEN, p. 1](https://www.corning.com/media/worldwide/coc/documents/Fiber/product-information-sheets/PI-1424-AEN.pdf#page=1)

[Ansys Optics  |  Single-mode fiber coupling in OpticStudio, Ansys Zemax](https://optics.ansys.com/hc/ja/articles/42661682185107-OpticStudio-%E3%81%A7%E3%81%AE%E3%82%B7%E3%83%B3%E3%82%B0%E3%83%AB%E3%83%A2%E3%83%BC%E3%83%89-%E3%83%95%E3%82%A1%E3%82%A4%E3%83%90%E7%B5%90%E5%90%88)

[GitHub  |  webworn/zemax-mcp-server, d3a4467](https://github.com/webworn/zemax-mcp-server/tree/d3a4467b6ca509e4ab82b3e3a33f6f95a6eb6e48)
