$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (Test-Path -LiteralPath 'dist/PhotonStation') {
    Rename-Item -LiteralPath 'dist/PhotonStation' -NewName "Previous-$(Get-Date -Format 'yyyyMMdd-HHmmss-fff')"
}
& .\.venv\Scripts\python.exe -X utf8 -m PyInstaller --windowed --onedir --name PhotonStation --hidden-import pyvisa_sim.highlevel --collect-data pyvisa_sim --add-data 'station/devices.yaml:station' --add-data 'station/zemax_pop.csv:station' main.py
if ($LASTEXITCODE -ne 0) {throw 'Build failed'}
