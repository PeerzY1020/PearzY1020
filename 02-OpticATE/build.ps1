$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8='1'
if (Test-Path -LiteralPath 'dist\OpticATE') {
    $backup = "dist\previous-$(Get-Date -Format 'yyyyMMdd-HHmmss-fff')"
    Rename-Item -LiteralPath 'dist\OpticATE' -NewName (Split-Path -Leaf $backup)
    Write-Output "Previous build preserved at $backup"
}
& .venv\Scripts\python.exe -X utf8 -m PyInstaller --noconfirm --windowed --onedir --name OpticATE --hidden-import pyvisa_sim.highlevel --collect-data pyvisa_sim --add-data 'ate/devices.yaml:ate' --add-data 'ate/down.svg:ate' main.py
if ($LASTEXITCODE -ne 0) {throw 'Build failed'}
Copy-Item -LiteralPath plans -Destination dist\OpticATE -Recurse -Force
