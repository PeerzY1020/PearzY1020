#requires -Version 7.0
param([string]$WebViewPackage="$HOME/.nuget/packages/microsoft.web.webview2/1.0.3179.45")
$ErrorActionPreference='Stop'
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    node.exe build.js
    if($LASTEXITCODE){throw 'HTML build failed'}
    $compiler=Join-Path $env:windir 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    if(!(Test-Path -LiteralPath "$WebViewPackage\lib\net462\Microsoft.Web.WebView2.Core.dll")){throw "WebView2 SDK missing. Provide -WebViewPackage pointing to the extracted Microsoft.Web.WebView2 1.0.3179.45 package."}
    $WebViewPackage=(Resolve-Path -LiteralPath $WebViewPackage).Path
    $options=@('/nologo','/target:winexe','/platform:x64','/optimize+','/codepage:65001','/out:LIV-Lab.exe','/win32manifest:desktop\app.manifest','/win32icon:desktop\LIV.ico','/r:System.Windows.Forms.dll','/r:System.Drawing.dll','/resource:LIV-Lab.html,LIV-Lab.html')
    foreach($lib in 'Microsoft.Web.WebView2.Core.dll','Microsoft.Web.WebView2.WinForms.dll'){
        $path=Join-Path $WebViewPackage "lib/net462/$lib"
        $options+="/r:$path"
        $options+="/resource:$path,$lib"
    }
    $options+="/resource:$WebViewPackage\runtimes\win-x64\native\WebView2Loader.dll,WebView2Loader.dll"
    & $compiler @options 'desktop\Program.cs'
    if($LASTEXITCODE){throw 'Compilation failed'}
    Get-Item -LiteralPath LIV-Lab.exe | Select-Object Name,Length
}finally{Pop-Location}

