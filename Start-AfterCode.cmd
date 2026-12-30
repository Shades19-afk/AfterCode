@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3.12 -m venv .venv || python -m venv .venv || goto fail
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import sys; sys.exit(sys.version_info[:2] != (3,12))" || goto fail
if not exist .venv\ready-12 (
  "%PY%" -m pip install -r requirements.txt || goto fail
  "%PY%" -m pip check || goto fail
  echo installed>.venv\ready-12
)
if not exist web\out\index.html (
  call npm --prefix web ci || goto fail
  call npm --prefix web run build || goto fail
)
if not defined AFTERCODE_PORT set "AFTERCODE_PORT=8765"
"%PY%" -m aftercode.product doctor --port "%AFTERCODE_PORT%" || goto fail
echo Visit http://127.0.0.1:%AFTERCODE_PORT% in your browser
"%PY%" -m aftercode.product serve --port "%AFTERCODE_PORT%"
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check Python 3.12, package access and INSTALLATION.md. If the port is busy set AFTERCODE_PORT=8877.
pause
exit /b 1
