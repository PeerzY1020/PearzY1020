param([string]$Sdk="$HOME/.nuget/packages/microsoft.web.webview2/1.0.3179.45")
$Sdk = (Resolve-Path -LiteralPath $Sdk).Path
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$lib=Join-Path $Sdk 'lib/net462'
$native=Join-Path $Sdk 'runtimes/win-x64/native/WebView2Loader.dll'
$core=Join-Path $lib 'Microsoft.Web.WebView2.Core.dll'
$win=Join-Path $lib 'Microsoft.Web.WebView2.WinForms.dll'
$exe=Join-Path $root 'DDM-Lab.exe'
$icon=Join-Path $PSScriptRoot 'ddm.ico'
Add-Type -AssemblyName System.Drawing
$bitmap=[Drawing.Bitmap]::new(64,64)
$g=[Drawing.Graphics]::FromImage($bitmap)
$g.SmoothingMode='AntiAlias'
$g.Clear([Drawing.ColorTranslator]::FromHtml('#3A6A9B'))
$pen=[Drawing.Pen]::new([Drawing.Color]::White,5)
$g.DrawLines($pen,[Drawing.Point[]]@('5,35','18,35','26,14','38,50','46,27','51,35','59,35'))
$stream=[IO.File]::Create($icon)
[Drawing.Icon]::FromHandle($bitmap.GetHicon()).Save($stream)
$stream.Dispose()
$pen.Dispose()
$g.Dispose()
$bitmap.Dispose()
node (Join-Path $root 'build.js')
if($LASTEXITCODE){throw 'HTML build failed'}
Copy-Item -LiteralPath (Join-Path $Sdk 'LICENSE.txt'),(Join-Path $Sdk 'NOTICE.txt') -Destination $PSScriptRoot -Force
& "$env:windir/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /target:winexe /optimize+ /platform:x64 /codepage:65001 "/out:$exe" "/win32icon:$icon" "/win32manifest:$PSScriptRoot\app.manifest" "/r:$core" "/r:$win" "/resource:$core,Core" "/resource:$win,WinForms" "/resource:$native,loader" "/resource:$root\DDM-Lab.html,frontend" "/resource:$Sdk\LICENSE.txt,License" "/resource:$Sdk\NOTICE.txt,Notice" "$PSScriptRoot\App.cs"
if($LASTEXITCODE){throw 'EXE build failed'}
Get-Item -LiteralPath $exe | Select-Object FullName,Length

