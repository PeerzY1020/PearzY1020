# 外部参考项目与数据包

本文件记录本轮检索得到的可迁移做法，以及它们在九个项目中的落点。外部项目只作为实现参考，当前项目的界面风格和本地数据口径保持不变。

## 可直接借鉴的开源项目

| 方向 | 参考项目 | 可迁移做法 | 当前落点 |
|---|---|---|---|
| Zemax 自动化 | `MREYE-LUMC/ZOSPy`、`ansys/pyzemax-opticstudio` | 将 ZOS-API 分析封装成可复用调用，统一环境、版本和结果输出 | `03-ZemaxCoupling/src` 保留独立脚本入口，后续把 POP、波长和公差分析统一成分析任务 |
| LabVIEW/桌面验收 | `com55/pyside6-mcp` | 通过控件树、日志和截图进行界面验收，减少只看静态截图 | `01-Alignment`、`02-OpticATE`、`04-EDFA` 已有验收入口，继续补实时状态和记录链路 |
| CODESYS 虚拟调试 | `SulTud/unity-codesys-virtual-commissioning` | 用外部黑盒测试驱动 PLC，保留故障注入、首故障、恢复条件和可回放记录 | `08-PLCStation` 已有 Modbus 验收、故障注入、按 PLC 扫描号判断的数据新鲜度看门狗与恢复事件记录 |
| 制造质量数据 | UCI SECOM | 用真实制造过程数据补充缺失值、类别不平衡和标签分组变量筛查 | `07-QualityLab` 已生成 590 项 Welch/Fisher 检验及 BH 校正结果，不混入光模块固化主案例 |
| 光放大器实验数据 | `functions-lab/COSMOS-EDFA-Dataset` | 按设备、通道、功率和复测批次做一致性、漂移和可疑读数分析 | `04-EDFA` 已固定上游提交并生成离线缓存 |
| 光模块诊断协议 | `sonic-net/sonic-platform-common`、SFF-8472、SFF-8636、CMIS | 对 EEPROM 页、倍率码、告警阈值和缺失读数做交叉核对 | `05-DDM` 已有样本解析和交叉核对入口 |

## 已纳入的数据

### UCI SECOM

文件位于 `07-QualityLab/input/external/secom.zip`，原始摘要位于 `secom_summary.json`，按标签筛查结果位于 `secom_feature_screen.csv`。数据包含 1,567 条记录、590 个过程变量和二分类标签，原始缺失比例约为 4.54%。它用于独立的外部制造质量基准，当前不替换光模块固化 DOE 数据。

### COSMOS EDFA Dataset

`04-EDFA` 已按固定上游提交保存导入说明和校验信息，支持设备、通道、加载路数、输入功率、复测配对和漂移统计。

### DDM 协议参考

`05-DDM` 使用标准文档与 `sonic-net/sonic-platform-common` 的解码逻辑进行交叉核对。当前仓库没有找到足够稳定、许可清晰且覆盖完整 CMIS 页面的公开硬件原始转储，因此继续使用项目内可复现样本。

## 可继续接入的数据包

| 数据包 | 适配项目 | 可以直接拿来做什么 | 当前处理 |
|---|---|---|---|
| [Tennessee Eastman Dataset](https://github.com/Blound04/tennessee-eastman-dataset) | `07-QualityLab`、`08-PLCStation` | 过程变量、正常工况、21 类故障和批次重复，可用于过程监控、故障分类、报警延迟与回放逻辑 | 已完成来源核查，先作为外部过程控制基准，不混入光模块数据 |
| [COSMOS EDFA Dataset](https://github.com/functions-lab/COSMOS-EDFA-Dataset/tree/06339a7e50ddfd48a04f6de558eecb6e1a964786) | `04-EDFA` | 放大器增益、平坦度、复测配对和通道漂移 | 已随项目固定版本接入 |
| [UCI SECOM](https://archive.ics.uci.edu/dataset/179/secom) | `07-QualityLab` | 缺失值、类别不平衡、变量筛选和制造异常预警 | 已下载压缩包并生成摘要，页面已提供入口 |
| SFF-8472、SFF-8636、CMIS 样例与 [SONiC 平台代码](https://github.com/sonic-net/sonic-platform-common) | `05-DDM` | EEPROM 页、倍率码、阈值和告警位的交叉核对 | 已用于协议样本验收，继续保留项目内可复现样本 |

目前没有找到能直接对应本项目 1550 nm 光纤耦合光路或完整激光器 L-I-V 元数据的稳定公开原始测量包，所以 `01`、`03`、`06` 继续使用可复现仿真数据，外部数据用于方法对照和流程验收。

## 暂不直接引入的内容

- Zemax 和光纤耦合继续使用现有 POP 记录和可复算模型。
- LIV 继续使用可控的多温度仿真，外部候选数据只作为方法参考。
- CODESYS 工站没有通用的公开生产数据集，项目更适合使用状态轨迹、故障注入记录和外部黑盒验收作为证据。

## 复现

SECOM 数据重新获取和解压可运行 `pwsh -File 07-QualityLab/tools/import_secom.ps1`。其余数据项目按各自 README 中的上游提交、来源和复现命令执行。

