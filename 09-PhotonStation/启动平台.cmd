@echo off
setlocal
cd /d "%~dp0"
if exist "dist\PhotonStation\PhotonStation.exe" (
  start "" "dist\PhotonStation\PhotonStation.exe"
  exit /b
)
if not exist ".venv\Scripts\python.exe" (
  uv venv --python 3.12 || goto failed
  uv pip install -r requirements.lock || goto failed
)
".venv\Scripts\python.exe" -X utf8 main.py
if errorlevel 1 goto failed
exit /b
:failed
pause
exit /b 1
