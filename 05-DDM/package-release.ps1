$ErrorActionPreference='Stop'
$zipPath=Join-Path (Split-Path -Parent $PSScriptRoot) 'DDM-Lab.zip'
$tmp=$zipPath+'.'+[guid]::NewGuid().ToString('N')+'.zip'
[IO.Compression.ZipFile]::CreateFromDirectory($PSScriptRoot,$tmp,[IO.Compression.CompressionLevel]::Optimal,$false)
$archive=[IO.Compression.ZipFile]::OpenRead($tmp)
try {
    foreach($name in @('DDM-Lab.exe','DDM-Lab.html','labview/DDM_Station.vi','desktop/App.cs','tests/workbench.cjs')){
        if($archive.GetEntry($name).Length -le 0){throw "Missing entry $name"}
    }
} finally {$archive.Dispose()}
[IO.File]::Move($tmp,$zipPath,$true)
Get-Item -LiteralPath $zipPath | Select-Object FullName,Length

