# PhotonStation 光通信器件自动耦合与光电性能测试平台

借助 4 台 PyVISA-sim 虚拟仪器完成自动耦合、光电测试、复测和 SQLite 追溯。

![PhotonStation 测试回放](evidence/replay.png)

Optical Alignment and Automated Test System

## 首次操作

把 Windows x64 发布压缩包完整解压到有读写权限的本地目录，保留 `PhotonStation.exe` 同级的 `_internal` 文件夹，双击 `PhotonStation.exe` 就能启动。

软件默认加载产品方案 `SMF-1310` 和正常样品 `DEMO-0001`。点“开始测试”，或在 SN 输入框里直接按回车键，就会跑完单件测试。

在全新数据库里，默认正常样品 `DEMO-0001` 会跑 81 个寻峰点和 41 个扫描点，典型阈值电流约 12.546 mA，40 mA 下的光功率约 4.0816 mW。其他样品的寻峰点数可变。

界面内置了 7 种测试场景，分别是正常、发光效率低、固化偏移、供电欠压、无光、超时和源表缺测。单次测试结束后会返回 4 种状态标记。

- `PASS` 表示测试完成，全部指标合格。
- `FAIL` 表示测试完成，存在指标超限。
- `ERROR` 表示遇到通信异常、超时或源表缺测等运行故障。
- `STOP` 表示测试在运行途中被手动中止。

点“复测”会沿用当前历史记录的参数配置和同一 SN，启动前可以切换仿真场景。点“下一件”会自动生成新的样品编号。

在“历史追溯”页可以按产品型号、批号或 SN 搜索记录，双击目标行就能看曲线和判定结果。点“导出本次结果”会在 `data/exports` 目录下新建独立文件夹，同时输出 Excel、CSV 和 JSON 三种文件，SCPI 日志也在导出文件里。本地全部测试记录都存在 SQLite 数据库 `data/station.db` 中。

点击工位右上角**工位配置**展开侧栏，窗口较窄时自动收起。测试结束或载入历史后，点击**寻峰回放**、**暂停回放**或拖动底部滑块，可按已采样顺序同步查看 XY、三轴位置和功率，最终读数、判定和导出内容不变。点击 **L–I** / **V–I** 切换功率和电压曲线，点击**规格判定**或 **DDM** 切换结果表。

![寻峰轨迹和功率曲线](evidence/pass.png)

## 功能演示

在“产品与方案”页修改耦合或扫描参数后，可以把当前配置另存为新的产品型号。

在“公差与 DOE”页，系统会对 X 预偏、固化温度和 Y 预偏跑 2³ 全因子仿真，每组运行 4 次。点“填入方案草稿”会把平均损耗最低的那组参数填进草稿。接着点“保存并应用”让方案生效，再用同一型号和同一 SN 点“开始测试”进行对比。“复测”会沿用历史记录的原有参数，不能拿来切换参数。

在“过程监控”页可以生成 40 件演示批次，第 33 件样品会注入低发光效率异常，双击异常行就能定位到这件的详情。

SPC 按产品、批次和参数快照分组统计，只取完成判定的第 1 次测试记录。系统用前 20 件建立 I-MR 控制限，通过平均移动极差除以 1.128 估算过程标准差 σ。Cp 和 Cpk 只针对基准光功率计算，属于教学计算，过程失控时不能拿来推断量产能力。

## 方法与限制

自动耦合仿真在 1 mW 参考光下先在 XY 平面蛇形粗扫，再沿 XYZ 三轴坐标爬山精调并回位，光耦合效率按简化高斯重叠模型计算。固化位移模型作用于 0–40 mA 扫描过程，扫描结果用分段线性最小二乘法拟合。DDM 只做内部校准，对应 A2h 字节 96–105。

底层设备交互由 4 台 PyVISA-sim 虚拟仪器驱动，使用自定义 SCPI 指令通信，当前版本没有连接真实硬件。

在 1550 nm、5.2 μm 配置下，界面会显示 7 个历史 POP 对照点，数据读自 `ZemaxCoupling/data/zemax_pop.csv` 的随包副本 `station/zemax_pop.csv`。项目不含实时 Zemax 联调，也不提供 LabVIEW 和 PLC 控制接口。

## 源码复现

开发环境用 Python 3.12。在项目根目录按顺序跑完下面几条命令，就能建虚拟环境、装锁定依赖、跑测试并启动 `main.py`。

```powershell
uv venv --python 3.12
uv pip install -r requirements.lock
.venv\Scripts\python.exe -X utf8 -m pytest -q
.venv\Scripts\python.exe main.py
```

需要打 Windows 发布包时，在 PowerShell 7 里运行构建脚本。

```powershell
./build.ps1
```

项目可选接入 GitHub 仓库 `com55/pyside6-mcp` 提供的 stdio 服务。下面命令会在独立虚拟环境里装好依赖并跑自检，测试只用临时数据库，不会改动本地业务数据。

```powershell
uv venv .mcp --python 3.12
uv pip install --python .mcp/Scripts/python.exe -r dev/mcp.lock
.mcp\Scripts\python.exe -X utf8 dev/mcp_check.py
```
