# 基于 PLC 的光模块自动化测试设备仿真

在 Node.js 24 环境下运行 `启动工站.cmd`，支持 CODESYS 仿真与回放。

![基于 PLC 的光模块自动化测试设备仿真](evidence/replay.png)

## 启动入口与运行依赖

- **Windows x64 桌面版**构建后双击「光模块测试工站.exe」启动，内置 Node.js 24.18.0 和界面，需安装 .NET Framework 4.8 与 Edge WebView2 Runtime。实时仿真需另装 CODESYS V3.5 SP22 Patch 6 与 Scripting 4.2，默认查找 `E:\CODESYS\CODESYS\Common\CODESYS.exe`，可用环境变量 `CODESYS_EXE` 和 `CODESYS_PROFILE` 修改。找不到可执行文件会自动进入只读回放，参数 `--replay` 也可直接回放。
- **源代码浏览器版**安装 Node.js 24 后，运行 `启动工站.cmd`。仅回放时运行 `node station.mjs --replay`。

## 运行与验收回放

- 实时仿真时，顶栏显示仿真在线且左侧就绪后，可选择单件或连续运行，支持暂停、恢复和本件后停机，点击退出按钮确认后停止。
- 待机时点击验收回放，默认从末帧开始，点击重播从头播放，点击工件编号 `OM-0007` 定位 `E104`。
- 回放取自原始 `trace.csv` 和 `records.csv`，列表为全批次记录，顶部统计截至所选时刻，非现场实测。

## 记录目录与重新构建

- 桌面版完整 CSV 保存到 `%LOCALAPPDATA%\PLCStation08\records`，源代码浏览器版记录保存在 `runtime` 目录。
- 用 `pwsh -File .\desktop\build.ps1` 重新构建，依赖 Node 24.18.0、.NET Framework x64 `csc.exe` 与 NuGet 缓存 `Microsoft.Web.WebView2 1.0.3179.45`。

## 演示操作

1. 判定采用示例阈值，Tx 在 -3 到 0 dBm、ER 至少 3.5 dB 且误码数为 0 视为合格。混合批次每第 4 件为低功率，也可手动指定合格、低功率或误码。运行中执行暂停会冻结计时和动作，但控制器暂停时继续检查传感器。
2. 走低功率路线时，选择低功率样品（或运行混合批次至第 4 件）并点击单件运行，工站完成对接与虚拟 ATE 握手后因功率低于阈值判为 NG 并分拣出料。
3. 走测试超时路线时，先注入测试超时故障再点击单件运行，工站在虚拟 ATE 握手阶段等待回执 4 秒后触发 E104 报警。处理时须先解除故障注入再执行异常复位，机构回退后该工件作为中断件单列，不计入 NG。

可注入 E101 到位信号丢失、E102 夹具卡滞、E103 对接卡滞、E104 测试超时与 E105 回执错号，程序另检测 E106 退回超时、E107 分拣异常与 E108 松夹超时。

工站 HMI 的测试超时 E104 与复位场景。

![E104 测试超时](evidence/alarm.png)

![复位后](evidence/recovery.png)

## 架构与实现

控制逻辑运行在真实 CODESYS 内置仿真中，通过 GitHub `codesys-mcp-toolkit` 的 stdio MCP 接入。PLC 程序采用 50 ms 周期的 ST 状态机，按顺序执行上料检测、夹紧、光纤对接、虚拟 ATE 握手、判定、退回、选分拣通道与松夹出料。运动部分由 `FB_Axis` 做归一化行程模拟，互锁逻辑采用 `FB_Permit` 梯形图实现。

网页 HMI（127.0.0.1 端口 18088）与 Modbus TCP 代理（127.0.0.1 端口 15028）是 Node.js 的两个并列入口，共用 CODESYS 内置仿真数据。样例数据保存在 `evidence/records.csv`。

CODESYS 中的 FB_Permit 梯形图，互锁控制测试许可与 OK、NG 分拣。

![FB_Permit 互锁逻辑](evidence/FB_Permit.png)

CODESYS 中的 PLC_PRG 主程序，按 50 ms 周期执行。

![PLC_PRG 状态机](evidence/PLC_PRG.png)

## 仿真结果与适用范围

PLC 工程完整编译 0 错误 0 警告，另有单步测试。独立 `pymodbus` 测试 13 项全部通过，实测 10 件为 3 OK、2 NG、5 ABORT。正常件耗时 188 次扫描即 9.40 秒，不含暂停，不是真机节拍。

本项目仅限软件仿真，未接入真实 PLC、光模块和仪表，也未验证安全回路、伺服及真机节拍。

---

## 文件与复现入口

| 内容 | 路径或命令 |
| --- | --- |
| CODESYS 工程 | [Station08.project](plc/Station08.project) |
| 主程序、行程模拟、梯形图定义 | [PLC_PRG.st](plc/PLC_PRG.st) · [FB_Axis.st](plc/FB_Axis.st) · [FB_Permit.json](plc/FB_Permit.json) |
| 工步与寄存器 | [工步表](plc/states.csv) · [FC03](plc/registers.csv) · [FC06](plc/commands.csv) |
| Modbus TCP | 127.0.0.1，端口 15028，Unit ID 1，地址从 0 起，FC06 写 100，FC03 读 40 至 42 确认执行状态 |
| 源码重建 | `node.exe engine/build.mjs` → `runtime/Station08.project`，保留原工程 |
| 单步验收 | `node.exe tests/step.mjs` → `runtime/step.txt` |
| Modbus 验收 | 新启动工站就绪后，在项目目录执行 `pwsh -File .\复现测试.ps1`，使用 Python 3.12、pymodbus 3.16.3，运行期间请勿手动操作 |
| 工程与仿真证据 | [编译记录](evidence/build.txt) · [单步读数](evidence/step.txt) · [验收清单](evidence/acceptance.txt) · [轮询采样](evidence/trace.csv) · [工件明细](evidence/records.csv) |
| 桌面版验收 | [Modbus 检查](evidence/desktop/acceptance.txt) · [仿真记录](evidence/desktop/desktop-records.csv) · [前端操作](evidence/desktop/hmi.txt) · [验收回放](evidence/replay.png) |
| 画面 | [自动测试](evidence/active.png) · [超时报警](evidence/alarm.png) · [复位后](evidence/recovery.png) |
| MCP 来源与许可 | [版本、提交号和来源](vendor/ORIGIN.txt) · [许可证](vendor/LICENSE) |
| CODESYS 路径变量 | `CODESYS_EXE` 默认 `E:\CODESYS\CODESYS\Common\CODESYS.exe`，`CODESYS_PROFILE` 默认 `CODESYS V3.5 SP22 Patch 6` |
