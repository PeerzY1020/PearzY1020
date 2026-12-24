# DDM Lab

在浏览器打开 `DDM-Lab.html` 即可解析 SFF 与 CMIS 样例数据。

![DDM Lab](docs/preview.png)

在 Windows x64 上完成下方构建后可双击 `DDM-Lab.exe`。程序内嵌离线页面，无需启动浏览器或服务器，依赖 .NET Framework 4.6.2 或更高版本和 WebView2 运行时。在左侧选择通道，窄窗口从左上角展开侧栏。点击顶部的“动态仿真”进入仿真模式。

## 桌面版构建与测试

桌面宿主为 C# WinForms。首次运行会在 `%LOCALAPPDATA%\DDM-Lab` 写入 WebView2 加载器和用户配置。构建使用 Windows x64 的 .NET Framework 编译器、Node.js 和本地 NuGet 包 Microsoft.Web.WebView2 1.0.3179.45。若包在其他目录，请为构建脚本传入 `-Sdk` 和解压后的包路径。

```powershell
./desktop/build.ps1
node --test tests/parser.test.js tests/sim.test.js
# 需要 Playwright 和 Microsoft Edge
node tests/workbench.cjs
./package-release.ps1
```

在项目根目录执行 `DDM-Lab.exe --self-test`，自检结果和窗口截图保存在 `%TEMP%\DDM-Test-*`。自检自动选择临时保存路径，运行后退出。运行普通桌面版时，导出文件会弹出另存为窗口。

## 快速开始

页面默认载入一组 CMIS 八通道模拟快照，其中 `CH 03` 接收功率为 `0.0263 mW`（约 `-15.80 dBm`），低于低告警阈值 `0.0400 mW`（约 `-13.98 dBm`）。分析结果支持导出含原始页的 JSON、包含读数与阈值的 CSV，也可通过打印另存为 PDF。

在 DDM 目录中使用 Node.js 24 运行解析器或单元测试。

```powershell
node cli.js samples/sfp-low.bin
node cli.js samples/qsfp-4ch.hex auto csv
node --test tests/parser.test.js tests/sim.test.js
```

## 动态仿真

可切换 CMIS 8 通道、SFF-8636 4 通道和 SFF-8472 单通道，默认 CMIS CH 03。点击“演示断纤与恢复 · 30 s”播放全程，倍速可调，支持 10×。0–5 秒正常，6–17 秒每个仿真秒损耗增 1 dB。18–21 秒断纤至 0 mW，22 秒恢复，30 秒暂停。支持单步推进或预设故障。暂停时改单个参数自动走一步。左侧“温循 / I²C”打开[温循与寄存器读取区](labview/README.md)。

每个仿真秒先写模拟原始寄存器，再由解析器解码。温度做一阶响应，稳态值比环境高 15 ℃，时间常数 12 秒。本端 Rx dBm 为对端 Tx dBm 减链路损耗 dB，本端 Tx 独立。数值含固定种子微扰。参数未经实物标定，不模拟误码率与告警锁存。

“导出时序 CSV”保留最近 3600 帧，每通道一行。导出报告 JSON 可作快照重新导入。切换协议、重演、复位或退出前请保存。

## [LabVIEW 寄存器换算](labview/README.md)

LabVIEW 前面板与框图，将 5 组寄存器原始计数换算为温度、电压、偏置电流和收发光功率。

![DDM_Station.vi 前面板](labview/panel.png)

![DDM_Station.vi 程序框图](labview/diagram.png)

## 导入格式

支持导入 BIN、HEX、TXT、JSON，文件上限 1 MB，多字节字段按大端序解析。二进制与 HEX 文件按协议顺序拼接。

- SFF-8472 的完整 `A0` 占 256 字节，其后接 `A2`，两页完整时共 512 字节。若 `A0`、`A2` 各为 128 字节，须改用分页 JSON
- SFF-8636 使用 `lower`、`00`、`03` 或 `lower`、`00`、`01`、`02`、`03`，每段 128 字节
- CMIS 使用 `lower`、`00`、`01`、`02`、`11`，每段 128 字节

非连续采集请使用 `samples` 中的分页 JSON。`pages` 键为 `A0`、`A2` 或 `lower` 及十六进制页号字符串，页值支持空格分隔的 HEX 字符串或十进制整数字节数组。

## 判定逻辑与排查建议

读数越界与模块上报标志分开展示。阈值判定采用严格大于或严格小于，读数与某级阈值相等时不触发该级，但可能仍处于另一预警区。缺失值不补零，`0 mW` 显示为负无穷，导出 JSON 中的 `dbm` 字段为 `null`。

接收功率偏低不能直接判定模块损坏，需同时排查端面脏污、跳线弯折、链路插损偏高、对端发光衰减或接收器件异常。若读数越界与模块上报标志不一致，重点核查锁存状态、阈值配置及固件上报逻辑。

## 交叉核对

在 DDM 目录运行脚本，传入解压后的 `sonic-net/sonic-platform-common` 仓库目录（提交 `2a10767a39689c71c0c828b7ff056fbc0a7fd253`）。

```powershell
python -X utf8 tests/compare.py "../sonic-platform-common-master"
```

8 份模拟样本共 285 项交叉核对已通过，涵盖缺失读数与缺页的空值及保留倍率码，但不覆盖全部告警逻辑，详见 `docs/sonic-results.json`。另对 3 种协议在第 0、12、15、18、22、30 秒的 18 帧仿真数据核对了 684 项身份、读数和阈值，结果见 `docs/sonic-sim.json`。

## 范围说明

自带测试覆盖模拟快照和动态仿真。CMIS 面向 5.3 的基础诊断，支持单 bank 至多八个媒体通道，不支持硬件直连、VDM、CDB 或状态机控制。解析结果仅作测试排查参考，不构成任何协议符合性认证。

## 参考来源

- [SFF-8472](https://members.snia.org/document/dl/25916)
- [SFF-8636](https://members.snia.org/document/dl/26712)
- [OIF CMIS 5.3](https://www.oiforum.com/wp-content/uploads/OIF-CMIS-05.3.pdf)
- [sonic-net/sonic-platform-common](https://github.com/sonic-net/sonic-platform-common)
