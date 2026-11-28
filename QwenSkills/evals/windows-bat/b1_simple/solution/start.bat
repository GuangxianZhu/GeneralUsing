@echo off
setlocal
cd /d "%~dp0"
echo Checking for updates (git pull) ...
git pull --ff-only origin main
if errorlevel 1 echo Update skipped. Using the current version.
python tool.py
echo.
pause
