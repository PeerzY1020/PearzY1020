# 外部制造质量数据

本目录加入 UCI Machine Learning Repository 的 SECOM 数据包，作为质量分析页面的外部基准数据。数据来自半导体制造过程，包含 1,567 条记录、590 个过程变量和二分类结果标签。原始数据含缺失值，缺失比例约为 4.54%。

## 文件

- `secom.zip`：上游原始压缩包
- `secom_summary.json`：本项目生成的行数、类别分布、缺失率和高波动变量摘要
- `secom_feature_screen.csv`：590 个变量的有效样本、缺失率、两类均值、标准化差异与校正 q 值
- `secom_screen_summary.json`：页面摘要、显著项数量和标准化差异靠前的变量
- `secom/`：解压后的 `secom.data`、`secom_labels.data` 和 `secom.names`

## 用法

```powershell
pwsh -File tools/import_secom.ps1
E:\OptoTools\Python312\Scripts\python.exe -X utf8 tools/analyze_secom.py
```

导入脚本会在缺少压缩包时下载 SECOM 数据并解压到 `input/external/secom`。筛查脚本对每个变量计算 Welch 双样本检验及 Benjamini–Hochberg 校正 q 值，并用 Fisher 精确检验评估标签组缺失率差异及其校正值。

## 适配方式

- 用于展示缺失值处理、类别不平衡、变量筛选和故障预警基线
- 可接入 `07-QualityLab` 的 SPC、异常复盘和特征筛选页面
- 当前项目保留原有光模块固化 DOE 作为主案例，SECOM 作为独立外部基准

## 来源

UCI Machine Learning Repository，SECOM Data Set。原始数据和说明见 `secom.names`。

