param($Root=$env:ZEMAX_ROOT)
$ErrorActionPreference='Stop'
if (-not $Root) {
  foreach ($cand in @('C:\Program Files\Ansys Zemax OpticStudio 2024 R1', 'C:\Program Files\Zemax OpticStudio')) {
    if (Test-Path $cand) { $Root = $cand; break }
  }
}
if (-not $Root -or -not (Test-Path "$Root\ZOSAPI.dll")) {
  throw "未找到 OpticStudio 安装目录，请通过 -Root 或环境变量 ZEMAX_ROOT 指定"
}
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /platform:x64 "/r:$Root\ZOSAPI.dll" "/r:$Root\ZOSAPI_Interfaces.dll" "/out:$PSScriptRoot\Optics.exe" "$PSScriptRoot\Optics.cs"
if ($LASTEXITCODE) {throw "ZOS build failed"}
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /platform:x64 "/r:$Root\ZOSAPI.dll" "/r:$Root\ZOSAPI_Interfaces.dll" "/out:$PSScriptRoot\Pop.exe" "$PSScriptRoot\Pop.cs"
if ($LASTEXITCODE) {throw "ZOS build failed"}
