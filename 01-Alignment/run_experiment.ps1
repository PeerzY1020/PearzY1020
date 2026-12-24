$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
uv run --frozen python -X utf8 -m optical_alignment experiment --trials 1000 --output outputs/verified_1000
if($LASTEXITCODE) {throw 'Benchmark failed'}
