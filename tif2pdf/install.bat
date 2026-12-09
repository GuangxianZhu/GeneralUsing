@echo off
setlocal
set "PY=python"
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
%PY% -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 (
  echo.
  echo Install failed. Check Python / pip / network.
  pause
  exit /b 1
)
echo.
echo OK
pause
