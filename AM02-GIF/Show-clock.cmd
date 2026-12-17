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
"%PY%" -I -B -X utf8 screen.py clock
if errorlevel 1 goto problem
echo Swipe the panel to the clock view.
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
