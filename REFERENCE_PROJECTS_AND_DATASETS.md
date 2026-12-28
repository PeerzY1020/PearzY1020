# 数据来源与工具参考

## 数据

- [COSMOS EDFA](https://github.com/functions-lab/COSMOS-EDFA-Dataset/tree/06339a7e50ddfd48a04f6de558eecb6e1a964786) 用于 [04 的增益和复测分析](04-EDFA/README.md#导入与复现)。原始 ZIP 需单独下载。
- [UCI SECOM](https://archive.ics.uci.edu/dataset/179/secom) 用于 [07 的变量筛查](07-QualityLab/input/external/README.md)。[原始压缩包](07-QualityLab/input/external/secom.zip)随仓库提供，数据与光模块固化仿真分开统计。
- [05 的寄存器样本](05-DDM/samples)由软件模拟，按 [SFF-8472、SFF-8636 和 CMIS 5.3](05-DDM/README.md#参考来源) 解码，并与 [SONiC](https://github.com/sonic-net/sonic-platform-common/tree/2a10767a39689c71c0c828b7ff056fbc0a7fd253) 交叉核对。

## 工具与实现参考

| 用途 | 项目 |
| --- | --- |
| Zemax 自动化 | [zemax-mcp-server](https://github.com/webworn/zemax-mcp-server/tree/d3a4467b6ca509e4ab82b3e3a33f6f95a6eb6e48)、[ZOSPy](https://github.com/MREYE-LUMC/ZOSPy)、[pyzemax-opticstudio](https://github.com/ansys/pyzemax-opticstudio) |
| LabVIEW 程序框图 | [Own LabVIEW Studio](https://github.com/wtq1123/own-labview-studio) |
| PySide6 界面测试 | [pyside6-mcp](https://github.com/com55/pyside6-mcp) |
| CODESYS 仿真 | [工站所用工具及版本](08-PLCStation/vendor/ORIGIN.txt)、[虚拟调试示例](https://github.com/SulTud/unity-codesys-virtual-commissioning) |
