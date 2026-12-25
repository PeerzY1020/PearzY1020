# 外部制造质量数据

本目录加入 UCI Machine Learning Repository 的 SECOM 数据包，作为质量分析页面的外部基准数据。数据来自半导体制造过程，包含 1,567 条记录、590 个过程变量和二分类结果标签。原始数据含缺失值，缺失比例约为 4.54%。

## 文件

- `secom.zip`：上游原始压缩包
- `secom_summary.json`：本项目生成的行数、类别分布、缺失率和高波动变量摘要
- `secom/`：解压后的 `secom.data`、`secom_labels.data` 和 `secom.names`

## 用法

```powershell
pwsh -File tools/import_secom.ps1
```

脚本会在缺少压缩包时下载 SECOM 数据并解压到 `input/external/secom`。

## 适配方式

- 用于展示缺失值处理、类别不平衡、变量筛选和故障预警基线
- 可接入 `07-QualityLab` 的 SPC、异常复盘和特征筛选页面
- 当前项目保留原有光模块固化 DOE 作为主案例，SECOM 作为独立外部基准

## 来源

UCI Machine Learning Repository，SECOM Data Set。原始数据和说明见 `secom.names`。

