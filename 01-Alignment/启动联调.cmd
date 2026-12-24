@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" uv sync --frozen
".venv\Scripts\python.exe" -X utf8 -m optical_alignment gui
if errorlevel 1 pause
