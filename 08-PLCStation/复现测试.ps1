$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$ev=Invoke-RestMethod -Uri 'http://127.0.0.1:18088/state'
if (-not $ev.online -or $ev.data.State -ne 10 -or $ev.data.PartNo -ne 0 -or $ev.data.FeedHold -or $ev.data.Inject -or $ev.data.ProfileID) {throw '请从新启动且已就绪的工站开始，保持默认设置。'}
$py=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if(-not (Test-Path -LiteralPath $py)){$py='python.exe'}
& $py -X utf8 -B tests/modbus.py
if($LASTEXITCODE -ne 0){throw 'Modbus 测试失败'}
Write-Output '13 项检查通过。日志保存在 runtime/acceptance.txt 和 runtime/trace.csv。'
