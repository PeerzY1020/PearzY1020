@echo off
cd /d "%~dp0"
if exist "dist\OpticATE\OpticATE.exe" (
 start "" "dist\OpticATE\OpticATE.exe"
) else (
 start "" ".venv\Scripts\pythonw.exe" -X utf8 main.py
)
