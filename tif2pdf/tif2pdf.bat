@echo off
setlocal
rem Double-click: open the window.  Drag TIF files / folders onto this file: convert directly.
set "PY=python"
set "PYW=pythonw"
where py >nul 2>nul
if not errorlevel 1 (
  set "PY=py -3"
  set "PYW=pyw -3"
)
if "%~1"=="" (
  start "" %PYW% "%~dp0tif2pdf.py"
  exit /b
)
%PY% "%~dp0tif2pdf.py" %*
echo.
pause
