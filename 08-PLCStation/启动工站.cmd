@echo off
setlocal
cd /d "%~dp0"
if /i "%~1"=="--headless" (
  node.exe station.mjs --headless
) else (
  node.exe station.mjs %*
)
if errorlevel 1 pause
