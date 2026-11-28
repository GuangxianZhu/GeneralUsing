@echo off
setlocal
cd /d "%~dp0"
echo [1/3] git pull ...
git pull --ff-only origin main
if errorlevel 1 echo       Update skipped. Using the current version.
echo [2/3] Python environment ...
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto :fail
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
if errorlevel 1 goto :fail
echo [3/3] Starting ...
".venv\Scripts\python.exe" -m app
goto :end
:fail
echo Setting up Python failed.
:end
pause
