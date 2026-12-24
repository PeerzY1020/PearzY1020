@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    uv sync --frozen
    if errorlevel 1 exit /b 1
)
"labview\Control.exe" --open
if errorlevel 1 pause
