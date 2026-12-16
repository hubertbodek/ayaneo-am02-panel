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
"%PY%" -I -B -X utf8 ekran.py zegar
if errorlevel 1 goto problem
echo Przesun ekran obudowy do widoku zegara.
if /I "%~1"=="--quiet" exit /b 0
pause
exit /b 0
:problem
echo Sprawdz komunikat powyzej i instrukcje START.md.
if /I not "%~1"=="--quiet" pause
exit /b 1
:test
"%PY%" -I -B -X utf8 ekran.py test
exit /b %errorlevel%
