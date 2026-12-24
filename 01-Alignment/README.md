# 光纤自动耦合与光功率闭环控制系统

结合 Python、LabVIEW 与 Zemax 实现光纤反馈寻峰软件仿真，并附带独立的三维高斯模型。

![光纤自动耦合与光功率闭环控制系统](outputs/playback.png)

在 Windows 本机独立目录中双击 `启动联调.cmd` 即可打开程序，界面默认回放最近一次含热力图的运行记录。整套工程包含三软件联调与独立快速三维高斯基准两部分，控制算法仅依据位置与功率读数决定下一步动作。

## 界面操作与编译环境

启动后默认打开最近带扫图的历史记录。左侧选择光学模型、随机种子和噪声标准差，点击“开始联调”（F5）运行。勾选“扫描最终 Z 平面”会加做 625 点，耗时不计入寻峰。点击“停止”（Esc）后，程序会在下一次反馈返回时中断。

点击功率曲线或拖动进度条可逐点查看。点击“播放”（Ctrl + 空格）自动回放，热力图与曲面固定为最终平面。移动鼠标可查看热力图最近网格点的功率和效率。上方的效率和损失来自光学模型，功率显示三次带噪声读数的均值，可能略高于 0 dBm。底部判定始终对应最终回位。

界面采用 PySide6、Matplotlib 和 SciPy。离线报告内嵌 Figtree 字体和 [OFL 许可](src/optical_alignment/OFL.txt)。

本机联调依赖安装于 `E:\ZEMAX` 的 OpticStudio 24 以及 32 位 LabVIEW 2024（24.1f0）。首次联调前或修改源码后编译辅助程序，运行 `./zemax/build.ps1` 和 `./labview/build.ps1`。

## 三软件联调

双击“打开主控VI.cmd”打开 LabVIEW，启动器会按工程当前位置填写命令路径。按 Ctrl+R 运行，按 Ctrl+E 切换到程序框图。首次运行需安装 uv 以创建 Python 环境。若移动了工程，请先关闭旧位置的同名 VI，再用启动器打开。

默认参数为 `POP 20261224 0.020 0`。四项依次为光学模型（POP 或 FICL）、整数随机种子、测量噪声标准差（dB）和扫图开关。最后一项改为 1 时，寻峰结束后另扫 625 点，双击“启动联调.cmd”即可在图形界面回放。扫图时间不计入寻峰耗时。

主控 `labview/FiberAlignment.vi` 通过 System Exec.vi 调用 Control.exe，接收实时读数、最终结果和异常信息。Python 根据指令位置和测量功率安排三轴搜索。每个位置用一次 Zemax 计算结果生成三份带独立噪声的 dBm 读数。LabVIEW 的 Mean (DBL).vi 求均值，General Polynomial Fit (LS).vi 对五点采样作二次拟合。拟合曲线开口向下且 a 小于 −10⁻⁹ 时，自定义 `FiberPeakStep.vi` 计算顶点 −b/(2a)，其余情况取采样最大值所在位置。Python 将步数限制在 ±2 内并复测。

`FiberPeakStep.vi` 由 [Own LabVIEW Studio](https://github.com/wtq1123/own-labview-studio) 通过 MCP 自动生成并连线，生成时调整了节点位置。图结构保存在同名 JSON 文件中。运行工程不依赖 MCP。可查看[主控前面板与框图](labview/documentation/VI.html)和[寻峰计算框图](labview/FiberPeakStep.png)。

LabVIEW 主控前面板与框图，输入四个仿真参数后按 Ctrl+R 运行。

![FiberAlignment.vi 前面板](labview/documentation/VIp.png)

[本次仿真结果](outputs/pop/20261225_034906_742017/result.json) · [113 个位置的寻峰轨迹](outputs/pop/20261225_034906_742017/trace.csv)

![FiberAlignment.vi 程序框图](labview/documentation/VId.png)

LabVIEW 框图，按 −b/(2a) 计算二次曲线顶点。

![FiberPeakStep.vi](labview/FiberPeakStep.png)

### 光学模型和输出

两种模型均采用 1550 nm 波长，按 1 mW 入射功率换算，忽略偏振。所有结果均来自仿真，未接入硬件。

- POP 使用自设计 N-BK7 双曲面非球面单透镜，前后表面半径分别为 +2.50326 mm 和 −2.50326 mm，圆锥系数均为 −2.251956425104。物距、中心厚度和名义像距分别为 5、2、5 mm，发射与接收束腰半径均为 5.2 µm。通过 ZOS-API 调用 OpticStudio 的物理光学传播和光纤耦合积分。128×128 网格的运行记录保存在 `outputs/pop`，包括处方 Asphere.zmx、配置 Asphere.CFG、逐点分析表头 headers.txt 和同轴辐照度 irradiance.csv。这份处方未经实物标定。8 个位置的 128、256、512 网格复核结果见 `outputs/pop_check/check.json`。
- FICL 使用 5 mm 焦距的近轴透镜，物距、像距均为 10 mm，发射与接收数值孔径均为 0.095，采样网格为 64×64。结果保存在 `outputs/joint`。

每次搜索包括初始测量 1 点、全域捕获 75 点、两轮逐轴精调 36 点和最终回位 1 点，共 113 个位置、339 次读数。搜索结束后才计算同轴参考效率。当前版本采用更严格的 100% 耦合上界，按 ideal_loss_db = −10 log₁₀(最终效率) ≤ 0.2 dB 判定。另存 loss_db = 10 log₁₀(同轴效率 / 最终效率) 供比较，部分离轴点略优于名义同轴点时该差值为负。早期记录按同轴参考判定，复核脚本保留了原口径。每次运行保留轨迹 trace.csv 和结果 result.json，启用扫图时另存 map.csv。

[主控联调样例](outputs/pop/20261224_185130_734272/result.json)包含 6 次自定义 VI 顶点计算。先执行 `./run_experiment.ps1` 生成 1000 组基准数据，再使用 `.venv\Scripts\python.exe -X utf8 tests\verify_results.py` 复核记录，或运行 `tests\check_pop.py` 重新调用 OpticStudio 检查网格收敛。

[六组主控测试](outputs/panel_summary.csv)使用 73001 至 73006 六个种子，噪声标准差依次按 0.015、0.035、0.050 dB 循环。按 100% 耦合上界复核，6 组均通过，最大损失为 0.000734 dB。8 个偏移点的 128 与 512 网格最大差异约为 0.00196 dB，细小的效率差别不足以说明实物精度。重新运行 tests/panel_series.py 会刷新六组测试索引，之后可运行 tests/verify_results.py 更新汇总。

右上角“扫图”记录包含二维功率图和三维效率图。“拟合”记录默认显示 Z 轴位置与最后一轮三轴拟合曲线。两类记录均可查看 XY 轨迹。运行失败时请检查本次输出目录中的 failure.json 和已写入的轨迹。

## 快速三维高斯基准

1000 组配对测试仅用于独立的 Python 高斯模型，涵盖全网格、分层螺旋加局部网格、带弱光捕获的爬山以及粗精两级四种算法。测试每 9 组轮换三档噪声与回差配置，发生随机掉光时原位最多重试两次，平台和测量耗时均为模拟值。

点击“算法仿真”可单独设置种子、噪声、机械回差、采样周期与爬山初始步长倍率。选择正常工况或六种故障预设，点击“运行四种算法”，再点表格中的算法查看功率与轨迹。平台超限时会截断指令并累计限位次数。连续 9 次掉光会触发中断，漂移过大也可能先耗尽采样预算。打开时自动预览，点击“运行四种算法”才会写入 outputs/simulation 下的独立目录。快速模型的行程与回差单位为 mm，光学联调位移单位为 µm。故障预设只作用于快速模型。

在 PowerShell 7 中运行 `./run_experiment.ps1` 即可复现实验，汇总报告生成在 `outputs/verified_1000/benchmark_report.html`。

## 复核

在工程根目录运行以下命令。安装 uv 并同步环境后，回放、快速仿真和离线验证不要求启动 LabVIEW 或 OpticStudio。

```powershell
uv sync --frozen
uv run --frozen python -X utf8 -m unittest discover -s tests
./run_experiment.ps1
uv run --frozen python -X utf8 tests/verify_results.py
uv run --frozen python -X utf8 tests/gui_checks.py
uv run --frozen python -X utf8 tests/workbench_check.py
```

本机使用 LabVIEW 2024 32 位和 OpticStudio 24。重新联调需要 NI 分析库及支持 ZOS-API 和 POP 的许可。若更换安装位置，可通过 LABVIEW_EXE、LV_ANALYSIS、ZEMAX_ROOT 指定开发环境程序、NI 分析库目录和 OpticStudio 安装目录。修改工程路径后使用“打开主控VI.cmd”，不要沿用 VI 保存的旧命令路径。
