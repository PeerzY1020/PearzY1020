param([string]$Zip = "input/external/secom.zip")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$zipPath = Join-Path $root $Zip
$external = Join-Path $root "input/external"
$extract = Join-Path $external "secom"
if (-not (Test-Path -LiteralPath $zipPath)) {
  Invoke-WebRequest -Uri "https://archive.ics.uci.edu/static/public/179/secom.zip" -OutFile $zipPath
}
Expand-Archive -LiteralPath $zipPath -DestinationPath $extract -Force
Write-Output "Extracted SECOM to $extract"

