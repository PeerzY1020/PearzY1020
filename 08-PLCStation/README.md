# 基于 PLC 的光模块自动化测试设备仿真

基于 CODESYS 内置仿真的光模块工站，包含上料、夹紧、对接、ATE 握手、质量判定、分拣和安全复位。

![工站运行回放](evidence/replay.png)

## 启动入口与运行依赖

- **Windows x64 桌面版**双击「光模块测试工站.exe」启动，内置 Node.js 24.18.0 和界面，需安装 .NET Framework 4.8 与 Edge WebView2 Runtime。实时仿真需另装 CODESYS V3.5 SP22 Patch 6 与 Scripting 4.2，默认查找 `E:\CODESYS\CODESYS\Common\CODESYS.exe`，可用环境变量 `CODESYS_EXE` 和 `CODESYS_PROFILE` 修改。找不到可执行文件会自动进入只读回放，参数 `--replay` 也可直接回放。
- **源代码浏览器版**运行 `启动工站.cmd`，需另装 Node.js 24。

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

工站覆盖八类锁存故障。E101 到位信号丢失、E102 夹具卡滞、E103 对接卡滞、E104 测试超时、E105 回执错号，及 E106 接口退回原点反馈丢失、E107 OK/NG 分拣许可同时丢失、E108 松夹到位反馈丢失。E106–E108 使用 PLC 内部虚拟传感信号抑制注入，注入在循环前设定并保持到目标工步，分别验证 S60、S70、S75 的 48/32/48 扫描超时。异常复位必须先解除注入，复位动作按接口退回、夹具松开顺序执行，中断工件记为 ABORT。

![FB_Permit 互锁梯形图](evidence/FB_Permit.png)

## 架构与实现

控制逻辑运行在真实 CODESYS 内置仿真中，通过 GitHub `codesys-mcp-toolkit` 的 stdio MCP 接入。PLC 程序采用 50 ms 周期的 ST 状态机，按顺序执行上料检测、夹紧、光纤对接、虚拟 ATE 握手、判定、退回、选分拣通道与松夹出料。运动部分由 `FB_Axis` 做归一化行程模拟，互锁逻辑采用 `FB_Permit` 梯形图实现。

网页 HMI（127.0.0.1 端口 18088）与 Modbus TCP 代理（127.0.0.1 端口 15028）是 Node.js 的两个并列入口，共用 CODESYS 内置仿真数据。样例数据保存在 `evidence/records.csv`。

Modbus FC03 地址 0–49 保留旧映射，其中 DINT 仅读取低 16 位。地址 50–67 存放 9 个完整的有符号 32 位数，采用高字在前格式且需单次连读两个寄存器，其中 Tick 位于 50–51。扫描号倒退时会锁定新命令，正常递增或连续两帧递增的初始化空站快照可触发重新同步，同时支持 DINT 回绕。

网关按 PLC 扫描号做通信看门狗。扫描号连续 3 秒不变化时，HMI 将数据标为过期并记录“通信看门狗触发”事件，停止接受新的控制命令；扫描号恢复递增后记录通信恢复。这样可以区分“轮询还在运行”和“控制器确实在执行扫描”。

可在不启动 CODESYS 的情况下运行 node --test tests/watchdog.test.mjs tests/registers.test.mjs，检查扫描新鲜度、超时锁存、恢复和参数校验。

## 仿真结果与验证边界

证据分为三层。第一，`evidence/build.txt` 记录 CODESYS 编译 0 错误、0 警告，以及内置仿真启动后的 PLC 状态读取。第二，`evidence/acceptance.txt` 对连接到工站 Modbus TCP 入口的 `pymodbus` 客户端运行 16 项验收，覆盖地址/命令拒绝、空料、暂停恢复、OK/NG 分拣、八类故障与有序复位、连续进料和状态互斥。另有 CODESYS 逐扫描验证确认 E106–E108 到达目标工步、锁存预期错误，并完成回零恢复。第三，桌面版原有 CSV 是软件仿真生成的 10 件记录，结果为 3 OK、2 NG、5 ABORT。本轮 Modbus 集成在同一 CODESYS 工程中另生成 13 件记录，包含 E106–E108 三件新增 ABORT，记录见 evidence/records.csv。正常件 188 个扫描周期，对应仿真计时 9.40 秒，不含暂停。这里的周期和件数均不是现场产能或真机测量。

本项目运行在 CODESYS 内置仿真，并通过本机 Modbus TCP 网关验收。未接入现场 PLC、光模块和仪表，也未验证安全回路、真实伺服、机械重复性或生产节拍。

---

## 简历表述

完成光模块自动化测试设备软件仿真，采用 50 ms 周期 ST 状态机控制上料检测到松夹出料流程，结合 `FB_Permit` 梯形图互锁与 `FB_Axis` 归一化行程模拟，并由 Node.js 提供网页 HMI 与 Modbus TCP 入口。CODESYS 内置仿真工程编译 0 错误、0 警告，16 项 Modbus 验收场景通过；扩展集成记录为 3 OK、2 NG、8 ABORT，其中新增故障回收部分仅属软件仿真，正常件 188 个扫描周期、仿真计时 9.40 秒。以上不是现场设备或真机节拍测试。

## 文件与复现入口

| 内容 | 路径或命令 |
| --- | --- |
| CODESYS 工程 | [Station08.project](plc/Station08.project) |
| 主程序、行程模拟、梯形图定义 | [PLC_PRG.st](plc/PLC_PRG.st) · [FB_Axis.st](plc/FB_Axis.st) · [FB_Permit.json](plc/FB_Permit.json) |
| 工步与寄存器 | [工步表](plc/states.csv) · [FC03](plc/registers.csv) · [FC06](plc/commands.csv) |
| Modbus TCP | 127.0.0.1，端口 15028，Unit ID 1，地址从 0 起，FC06 写 100，FC03 读 40 至 42 确认执行状态 |
| 源码重建 | `node.exe engine/build.mjs` → `runtime/Station08.project`，并将最新工程写回 plc/Station08.project |
| 单步验收 | `node.exe tests/step.mjs` → `runtime/step.txt` |
| Modbus 验收 | 新启动工站就绪后，在项目目录执行 `pwsh -File .\复现测试.ps1`，使用 Python 3.12、pymodbus 3.16.3，运行期间请勿手动操作 |
| 工程与仿真证据 | [编译记录](evidence/build.txt) · [单步读数](evidence/step.txt) · [验收清单](evidence/acceptance.txt) · [新增故障回收](evidence/fault-recovery.json) · [轮询采样](evidence/trace.csv) · [工件明细](evidence/records.csv) |
| 桌面版验收 | [Modbus 检查](evidence/desktop/acceptance.txt) · [仿真运行记录](evidence/desktop/desktop-records.csv) · [前端操作](evidence/desktop/hmi.txt) · [验收回放](evidence/replay.png) |
| 画面 | [自动测试](evidence/active.png) · [超时报警](evidence/alarm.png) · [复位后](evidence/recovery.png) |
| MCP 来源与许可 | [版本、提交号和来源](vendor/ORIGIN.txt) · [许可证](vendor/LICENSE) |
| CODESYS 路径变量 | `CODESYS_EXE` 默认 `E:\CODESYS\CODESYS\Common\CODESYS.exe`，`CODESYS_PROFILE` 默认 `CODESYS V3.5 SP22 Patch 6` |

