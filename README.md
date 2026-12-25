# PeerzY1020

光模块测试与工艺方向项目集，以仿真与数据分析为主，涵盖自动耦合、自动化测试、光学公差及 DOE/SPC。其中 04 使用 COSMOS 公开实验数据，其余为软件仿真或离线分析。

| 序号 | 项目名称 | 具体任务 |
| --- | --- | --- |
| 01 | [光纤自动耦合与闭环寻峰](https://github.com/PeerzY1020/PeerzY1020/tree/main/01-Alignment) | 结合 Python、LabVIEW 与 Zemax 实现反馈寻峰与高斯基准仿真 |
| 02 | [OpticATE 光模块自动化测试](https://github.com/PeerzY1020/PeerzY1020/tree/main/02-OpticATE) | 使用六台虚拟仪器仿真光模块回环测试与异常处理流程 |
| 03 | [单模光纤耦合公差分析](https://github.com/PeerzY1020/PeerzY1020/tree/main/03-ZemaxCoupling) | 基于 35 组 Zemax POP 结果和 10 万次蒙特卡罗开展 1550 nm 单模光纤公差仿真 |
| 04 | [EDFA 公开数据分析](https://github.com/PeerzY1020/PeerzY1020/tree/main/04-EDFA) | 利用 COSMOS 公开实验数据分析增益、平坦度与复测漂移 |
| 05 | [DDM 寄存器解析与仿真](https://github.com/PeerzY1020/PeerzY1020/tree/main/05-DDM) | 通过 DDM Lab 解析 SFF 和 CMIS 寄存器样例并运行动态仿真 |
| 06 | [激光器 L-I-V 变温仿真](https://github.com/PeerzY1020/PeerzY1020/tree/main/06-LIV) | 仿真激光器不同温度下的 L-I-V 曲线并提取阈值电流 |
| 07 | [耦合工艺质量分析](https://github.com/PeerzY1020/PeerzY1020/tree/main/07-QualityLab) | 针对固化预偏与耦合损耗仿真数据开展 DOE、SPC 与测量系统分析 |
| 08 | [光模块自动化工站仿真](https://github.com/PeerzY1020/PeerzY1020/tree/main/08-PLCStation) | 基于 CODESYS 仿真光模块上料、对接、测试分拣并提供离线回放 |
| 09 | [PhotonStation 综合测试平台](https://github.com/PeerzY1020/PeerzY1020/tree/main/09-PhotonStation) | 调用 4 台 PyVISA-sim 虚拟仪器完成寻峰、扫描、判定、复测与 SQLite 追溯 |

下载并解压仓库后，直接双击 `05-DDM/DDM-Lab.html`、`06-LIV/LIV-Lab.html` 或 `07-QualityLab/index.html` 即可查看，无需安装环境。

本轮外部项目和数据集的检索结果见 [REFERENCE_PROJECTS_AND_DATASETS.md](REFERENCE_PROJECTS_AND_DATASETS.md)。

## 项目图集

| 01 · 自动耦合回放 | 03 · Zemax POP 光斑 |
|:---:|:---:|
| [![01 · 自动耦合回放](https://raw.githubusercontent.com/PeerzY1020/PeerzY1020/main/01-Alignment/outputs/playback.png)](https://github.com/PeerzY1020/PeerzY1020/tree/main/01-Alignment) | [![03 · Zemax POP 光斑](https://raw.githubusercontent.com/PeerzY1020/PeerzY1020/main/03-ZemaxCoupling/figures/01_Zemax_POP.png)](https://github.com/PeerzY1020/PeerzY1020/tree/main/03-ZemaxCoupling) |

| 05 · LabVIEW 寄存器换算 | 08 · CODESYS 分拣互锁 |
|:---:|:---:|
| [![05 · LabVIEW 寄存器换算](https://raw.githubusercontent.com/PeerzY1020/PeerzY1020/main/05-DDM/labview/panel.png)](https://github.com/PeerzY1020/PeerzY1020/tree/main/05-DDM) | [![08 · CODESYS 分拣互锁](https://raw.githubusercontent.com/PeerzY1020/PeerzY1020/main/08-PLCStation/evidence/FB_Permit.png)](https://github.com/PeerzY1020/PeerzY1020/tree/main/08-PLCStation) |

