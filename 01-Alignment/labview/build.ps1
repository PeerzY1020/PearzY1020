$ErrorActionPreference='Stop'
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo "/out:$PSScriptRoot\Signal.exe" "$PSScriptRoot\Signal.cs"
if ($LASTEXITCODE) {throw "LabVIEW build failed"}
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo "/out:$PSScriptRoot\Control.exe" "$PSScriptRoot\Control.cs"
if ($LASTEXITCODE) {throw "Controller build failed"}
