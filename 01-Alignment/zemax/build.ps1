param($Root = ($env:ZEMAX_ROOT ?? 'E:\ZEMAX'))
$ErrorActionPreference='Stop'
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /platform:x64 "/r:$Root\ZOSAPI.dll" "/r:$Root\ZOSAPI_Interfaces.dll" "/out:$PSScriptRoot\Optics.exe" "$PSScriptRoot\Optics.cs"
if ($LASTEXITCODE) {throw "ZOS build failed"}
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /platform:x64 "/r:$Root\ZOSAPI.dll" "/r:$Root\ZOSAPI_Interfaces.dll" "/out:$PSScriptRoot\Pop.exe" "$PSScriptRoot\Pop.cs"
if ($LASTEXITCODE) {throw "ZOS build failed"}
