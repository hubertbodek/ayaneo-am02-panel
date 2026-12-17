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
if /I "%~1"=="--test" goto test
echo This operation writes files to the AM02 panel with UI 3.
echo Do not turn the computer off until it finishes.
choice /C NY /M "Install HOME LAB on the second clock of UI 3?"
if not "%errorlevel%"=="2" exit /b 0
"%PY%" -I -B -X utf8 screen.py install
if errorlevel 1 goto problem
echo Now run Show-GIF.cmd.
if /I "%~1"=="--quiet" exit /b 0
pause
exit /b 0
:problem
echo Check the message above and the instructions in START.md.
if /I not "%~1"=="--quiet" pause
exit /b 1
:test
"%PY%" -I -B -X utf8 screen.py test
exit /b %errorlevel%
