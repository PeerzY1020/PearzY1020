#requires -Version 7
param([string]$Sdk="$HOME\.nuget\packages\microsoft.web.webview2\1.0.3179.45")
$ErrorActionPreference='Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$node=(Get-Command node.exe).Source
if((& $node --version) -ne 'v24.18.0'){throw '请使用 Node.js 24.18.0，与 desktop/node-LICENSE.txt 对应。'}
$work=Join-Path $PWD "runtime\build-$([guid]::NewGuid().ToString('N'))"
$app=Join-Path $work 'app'
$null=New-Item -ItemType Directory -Path $app,"$app\evidence","$app\plc","$app\engine"
Copy-Item -LiteralPath $node,'web','vendor','station.mjs','desktop/node-LICENSE.txt' -Destination $app -Recurse
Copy-Item -LiteralPath 'evidence/trace.csv','evidence/records.csv' -Destination "$app\evidence"
Copy-Item -LiteralPath 'engine/mcp.mjs','engine/gateway.mjs','engine/watchdog.mjs','engine/recorder.mjs' -Destination "$app\engine"
Copy-Item -LiteralPath 'plc/Station08.project' -Destination "$app\plc"
Copy-Item -LiteralPath "$Sdk\lib\net462\Microsoft.Web.WebView2.WinForms.dll","$Sdk\lib\net462\Microsoft.Web.WebView2.Core.dll","$Sdk\runtimes\win-x64\native\WebView2Loader.dll","$Sdk\LICENSE.txt","$Sdk\NOTICE.txt" -Destination $app
[System.IO.Compression.ZipFile]::CreateFromDirectory($app,"$work\app.zip")
$stamp=(Get-FileHash -LiteralPath "$work\app.zip").Hash.Substring(0,12)
(Get-Content -LiteralPath 'desktop/Station.cs' -Raw -Encoding utf8).Replace('BUILDSTAMP',$stamp) | Set-Content -LiteralPath "$work\Station.cs" -Encoding utf8BOM
Add-Type -AssemblyName System.Drawing
$bitmap=[Drawing.Bitmap]::new(64,64)
$g=[Drawing.Graphics]::FromImage($bitmap)
$g.SmoothingMode='AntiAlias'
$g.Clear([Drawing.ColorTranslator]::FromHtml('#3A6A9B'))
$pen=[Drawing.Pen]::new([Drawing.Color]::White,5)
$g.DrawLines($pen,[Drawing.Point[]]@([Drawing.Point]::new(5,32),[Drawing.Point]::new(18,32),[Drawing.Point]::new(26,14),[Drawing.Point]::new(36,50),[Drawing.Point]::new(44,32),[Drawing.Point]::new(59,32)))
$icon=[Drawing.Icon]::FromHandle($bitmap.GetHicon())
$file=[IO.File]::Create("$work\station.ico")
$icon.Save($file)
$file.Dispose()
$g.Dispose()
$bitmap.Dispose()
$pen.Dispose()
$icon.Dispose()
$exe=Join-Path $PWD '光模块测试工站.exe'
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:x64 /optimize+ "/out:$exe" "/win32icon:$work\station.ico" "/resource:$work\app.zip,package" "/reference:$app\Microsoft.Web.WebView2.WinForms.dll" "/reference:$app\Microsoft.Web.WebView2.Core.dll" /reference:System.IO.Compression.dll /reference:System.IO.Compression.FileSystem.dll "$work\Station.cs"
if($LASTEXITCODE){throw 'EXE 编译失败'}
Get-Item -LiteralPath $exe | Select-Object Name,Length
if((Resolve-Path -LiteralPath $work).Path -eq (Join-Path $PWD ("runtime\"+(Split-Path -Leaf $work))) -and (Split-Path -Leaf $work) -match '^build-[0-9a-f]{32}$'){Remove-Item -LiteralPath $work -Recurse -Force}

