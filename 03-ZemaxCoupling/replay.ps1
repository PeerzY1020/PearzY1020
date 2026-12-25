#requires -Version 7.0
param([switch]$Zemax,[string]$Bridge,[string]$OutputDirectory)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$env:PYTHONUTF8='1'
$sha='d3a4467b6ca509e4ab82b3e3a33f6f95a6eb6e48'
if(-not $OutputDirectory){$OutputDirectory=Join-Path (Split-Path -Parent $PSScriptRoot) ('SMF-replay-'+(Get-Date -Format 'yyyyMMdd-HHmmssfff'))}
if(Test-Path -LiteralPath $OutputDirectory){throw "Choose a new folder for output"}
$dst=(New-Item -ItemType Directory -Path $OutputDirectory).FullName
foreach($d in 'data','figures','model','zemax_raw'){New-Item -Path (Join-Path $dst $d) -ItemType Directory | Out-Null}
Copy-Item -LiteralPath "$PSScriptRoot\src" -Destination $dst -Recurse
$argsUV=@('run','--no-project','--python','3.12','--with','numpy==2.5.5','--with','scipy==1.18.1','--with','matplotlib==3.11.2')
if($Zemax){
    if(-not $Bridge){
        $Bridge=Join-Path $dst 'bridge'
        git clone --no-checkout https://github.com/webworn/zemax-mcp-server.git $Bridge
        git -C $Bridge checkout --detach $sha
    }
    if((git -C $Bridge rev-parse HEAD) -ne $sha){throw 'MCP revision mismatch'}
    uv @argsUV --with 'pythonnet==3.2.1' --with 'mcp==1.30.0' python -X utf8 "$dst\src\zemax_mcp_run.py" $Bridge
}else{
    Copy-Item -LiteralPath "$PSScriptRoot\data\zemax_pop.csv" -Destination "$dst\data"
    Copy-Item -LiteralPath "$PSScriptRoot\zemax_raw\POP_1550.txt.gz" -Destination "$dst\zemax_raw"
    Copy-Item -LiteralPath "$PSScriptRoot\figures\00_Zemax.png" -Destination "$dst\figures"
}
uv @argsUV python -X utf8 "$dst\src\analyze.py"
uv @argsUV python -X utf8 "$dst\src\plots.py"
Write-Output $dst
