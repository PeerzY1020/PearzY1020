# 光模块测试与工艺仿真

04 分析 COSMOS 的 EDFA 实测数据，07 另用 UCI SECOM 做制造数据分析。其余案例使用仿真数据。

| 序号 | 项目 | 内容 |
| --- | --- | --- |
| 01 | [光纤自动耦合与闭环寻峰](01-Alignment) | Python、LabVIEW 与 Zemax 联调寻峰，另用高斯模型比较四种算法 |
| 02 | [OpticATE 光模块自动化测试](02-OpticATE) | 六台虚拟仪器模拟回环测试、灵敏度扫描和故障重试 |
| 03 | [单模光纤耦合公差分析](03-ZemaxCoupling) | 用 35 组 POP 结果校核模型，抽取 10 万组装配误差估算耦合损耗 |
| 04 | [EDFA 公开数据分析](04-EDFA) | 比较不同加载条件下的增益、平坦度与复测漂移 |
| 05 | [DDM 寄存器解析与仿真](05-DDM) | 解析 SFF 和 CMIS 寄存器，模拟断纤、恢复和温度循环 |
| 06 | [激光器 L-I-V 变温仿真](06-LIV) | 从不同温度下的 L-I-V 曲线提取阈值电流和斜率效率 |
| 07 | [耦合工艺质量分析](07-QualityLab) | 用 DOE 比较固化预偏方案，用控制图跟踪损耗和位移 |
| 08 | [光模块自动化工站仿真](08-PLCStation) | 在 CODESYS 中模拟上料、对接、测试、分拣和故障复位 |
| 09 | [PhotonStation 综合测试平台](09-PhotonStation) | 四台虚拟仪器执行寻峰和扫描，SQLite 保存每次测试和复测记录 |

解压后可用浏览器直接打开 [DDM Lab](05-DDM/DDM-Lab.html)、[LIV 网页版](06-LIV/web/LIV-Lab.html)、[LIV 历史回放版](06-LIV/LIV-Lab.html) 或 [质量分析看板](07-QualityLab/index.html)。

[数据来源与工具参考](REFERENCE_PROJECTS_AND_DATASETS.md)

## 项目图集

| 01 · 自动耦合 | 02 · OpticATE |
| --- | --- |
| [![光纤自动耦合](01-Alignment/outputs/preview.png)](01-Alignment) | [![光模块回环测试](02-OpticATE/evidence/preview.png)](02-OpticATE) |
| **03 · 光路公差分析** | **04 · EDFA** |
| [![单模光纤耦合公差分析](03-ZemaxCoupling/figures/preview.png)](03-ZemaxCoupling) | [![EDFA 光放大器分析](04-EDFA/checks/preview.png)](04-EDFA) |
| **05 · DDM** | **06 · LIV 网页版** |
| [![DDM 诊断](05-DDM/docs/preview.png)](05-DDM) | [![激光器变温扫描](06-LIV/web/preview.png)](06-LIV/web) |
| **07 · QualityLab** | **08 · PLC 工站** |
| [![工艺质量分析](07-QualityLab/preview.png)](07-QualityLab) | [![工站验收回放](08-PLCStation/evidence/preview.png)](08-PLCStation) |
| **09 · PhotonStation 测试工位** | **09 · PhotonStation 公差与 DOE** |
| [![PhotonStation 测试界面](09-PhotonStation/evidence/preview.png)](09-PhotonStation) | [![PhotonStation 公差与 DOE](09-PhotonStation/evidence/tolerance_doe.png)](09-PhotonStation) |

[自动耦合教学页](01-Alignment/lesson/preview.png) · [Zemax POP 原始光斑](03-ZemaxCoupling/figures/01_Zemax_POP.png) · [EDFA 分析报告](04-EDFA/checks/report.png) · [LabVIEW 寄存器换算](05-DDM/labview/panel.png) · [LIV 历史回放版](06-LIV/preview.png) · [QualityLab SPC 控制图](07-QualityLab/spc.png) · [CODESYS 分拣互锁](08-PLCStation/evidence/FB_Permit.png) · [PhotonStation 过程监控](09-PhotonStation/evidence/spc.png)
