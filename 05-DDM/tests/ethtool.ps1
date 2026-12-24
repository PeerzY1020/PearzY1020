# Source: https://github.com/cisco-open-source/ethtool/blob/master/sfpdiag.c
param([Parameter(Mandatory)][string]$SourcePath)
$ErrorActionPreference = 'Stop'
$SourcePath = (Resolve-Path -LiteralPath $SourcePath).Path
if ((Get-FileHash -LiteralPath $SourcePath).Hash -ne '8D4CEF58E667FE9784E57839B70D911DDC570B0956823B36D45364FB8CFE2077') {throw 'Expected reviewed cisco-open-source/ethtool sfpdiag.c'}
$root = Split-Path -Path $PSScriptRoot -Parent
$build = New-Item -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())) -ItemType Directory
$vswhere=Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
& (Join-Path $vs 'Common7\Tools\Launch-VsDevShell.ps1') -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location -LiteralPath $build.FullName
try {
 New-Item -ItemType Directory -Path arpa | Out-Null
 Copy-Item -LiteralPath $SourcePath -Destination sfpdiag.c
 '#include <winsock2.h>' | Set-Content -LiteralPath arpa/inet.h -Encoding utf8
 @"
#include <stdint.h>
typedef uint8_t __u8;
typedef uint16_t __u16;
typedef uint32_t __u32;
typedef int16_t __s16;
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
"@ | Set-Content -LiteralPath internal.h -Encoding utf8
 @"
#include "sfpdiag.c"
int main(int argc, char **argv){
 unsigned char data[512];
 FILE *f=fopen(argv[1],"rb");
 if (!f || fread(data,1,sizeof data,f)!=sizeof data) return 2;
 fclose(f);
 sff8472_show_all(data);
 return 0;
}
"@ | Set-Content -LiteralPath run.c -Encoding utf8
 cl.exe /nologo /I. /D_CRT_SECURE_NO_WARNINGS run.c ws2_32.lib
 if ($LASTEXITCODE) {throw 'Build failed'}
 foreach ($name in 'sfp-normal','sfp-edge','sfp-low') {
    Copy-Item -LiteralPath (Join-Path $root "samples/$name.bin") -Destination data.bin
    $lines = & .\run.exe data.bin
    if ($LASTEXITCODE) {throw 'ethtool failed'}
    $lines | Set-Content -LiteralPath (Join-Path $root "docs/ethtool-$name.txt") -Encoding utf8
    $result=node.exe (Join-Path $root 'cli.js') data.bin | ConvertFrom-Json
    $idx=1
    foreach ($i in 2,3,4,0,1){
        $line=$lines[$idx++]
        $values=[regex]::Matches(($line -split ':')[1],'-?\d+\.\d+')
        $tolerance=@(0.00501,0.000051,0.000501,0.000051,0.000051)[$i]
        if(!$values.Count -or [Math]::Abs([double]$values[0].Value-$result.rows[$i].value) -gt $tolerance){throw $line}
        if($i -in 3,4 -and [Math]::Abs([double]$values[1].Value-$result.rows[$i].dbm) -gt 0.00501){throw $line}
    }
    "$name passed"
 }
} finally { Pop-Location }
