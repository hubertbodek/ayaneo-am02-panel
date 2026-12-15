@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if defined AM02_PYTHON (
    set "PY=%AM02_PYTHON%"
    goto ready
)
set "PY=py.exe"
where py.exe >nul 2>nul
if not errorlevel 1 goto ready
set "PY=python.exe"
:ready
if "%~1"=="--probe" goto probe
if "%~1"=="--wake" goto wake
echo AYANEO AM02 - live metrics. Press Ctrl+C to stop.
"%PY%" -I -B am02.py --run --wake --status status.txt
if errorlevel 1 goto problem
exit /b 0
:probe
"%PY%" -I -B am02.py --probe
exit /b %errorlevel%
:wake
"%PY%" -I -B am02.py --wake
if errorlevel 1 goto problem
exit /b 0
:problem
echo Check Python 3.9+ and make sure COM1 is free.
pause
exit /b 1
