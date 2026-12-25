@echo off
setlocal
cd /d "%~dp0"
if /i "%~1"=="test" goto test
if /i "%~1"=="rebuild" goto rebuild
start "" "%~dp0index.html"
exit /b 0
:rebuild
set "TASK=build.py"
goto python
:test
set "TASK=test_quality.py"
:python
set "PY=E:\OptoTools\Python312\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto local
where uv.exe >nul 2>&1
if errorlevel 1 goto system
uv run --no-project --python 3.12 --with-requirements requirements.txt python -X utf8 -B "%TASK%"
exit /b %errorlevel%
:system
python -X utf8 -B "%TASK%"
exit /b %errorlevel%
:local
"%PY%" -X utf8 -B "%TASK%"
exit /b %errorlevel%
