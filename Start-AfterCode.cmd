@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3.12 -m venv .venv || python -m venv .venv || goto fail
)
if not exist .venv\ready-pixel (
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
  echo installed>.venv\ready-pixel
)
if not exist web\out\index.html (
  call npm --prefix web ci || goto fail
  call npm --prefix web run build || goto fail
)
echo Visit http://127.0.0.1:8765 in your browser
.venv\Scripts\python.exe -m aftercode serve
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup failed. Check Python 3.12 and the README.
pause
exit /b 1
