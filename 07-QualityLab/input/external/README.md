# 外部制造质量数据

[UCI SECOM](https://archive.ics.uci.edu/dataset/179/secom) 包含 1,567 条半导体制造记录、590 个过程变量及二分类标签，缺失值占 4.54%。

## 文件

- `secom.zip`：上游原始压缩包
- `secom_summary.json`：本项目生成的行数、类别分布、缺失率和高波动变量摘要
- `secom_feature_screen.csv`：590 个变量的有效样本、缺失率、两类均值、标准化差异与校正 q 值
- `secom_screen_summary.json`：页面摘要、显著项数量和标准化差异靠前的变量
- `secom/` 在运行 `tools/import_secom.ps1` 后生成，包含 `secom.data`、`secom_labels.data` 和 `secom.names`

## 重新筛查

在 `07-QualityLab` 目录安装[依赖](../../requirements.txt)后运行。

```powershell
pwsh -File tools/import_secom.ps1
.\.venv\Scripts\python.exe -X utf8 tools/analyze_secom.py
```

导入脚本会在缺少压缩包时下载 SECOM 数据并解压到 `input/external/secom`。筛查脚本对每个变量计算 Welch 双样本检验及 Benjamini–Hochberg 校正 q 值，并用 Fisher 精确检验评估标签组缺失率差异及其校正值。
