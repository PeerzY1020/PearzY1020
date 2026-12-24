$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
New-Item -ItemType Directory -Force -Path checks | Out-Null
$py = '.venv/Scripts/python.exe'
& $py -X utf8 -m PyInstaller --noconfirm --windowed --name EDFA --add-data "style.qss:." --exclude-module pytest main.py *> checks/build.log
if ($LASTEXITCODE -ne 0) {throw 'Build failed'}
Copy-Item -LiteralPath study.npz,快速上手.txt,分析报告.html -Destination dist/EDFA
$old=$env:QT_QPA_PLATFORM
try {
    $env:QT_QPA_PLATFORM='offscreen'
    $p=Start-Process -FilePath (Resolve-Path -LiteralPath dist/EDFA/EDFA.exe).Path -ArgumentList '--verify' -WorkingDirectory (Resolve-Path -LiteralPath checks).Path -PassThru -WindowStyle Hidden
    if (-not $p.WaitForExit(45000) -or $p.ExitCode -ne 0){throw 'Verification failed'}
    'EDFA.exe --verify passed' | Set-Content -LiteralPath checks/exe.log -Encoding utf8
} finally { $env:QT_QPA_PLATFORM=$old }


