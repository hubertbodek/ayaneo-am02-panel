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
echo Ta operacja zapisuje pliki na ekraniku AM02 z UI 3.
echo Nie wylaczaj komputera do zakonczenia.
choice /C NT /M "Zainstalowac HOME LAB na drugim zegarze UI 3?"
if not "%errorlevel%"=="2" exit /b 0
"%PY%" -I -B -X utf8 ekran.py wgraj
if errorlevel 1 goto problem
echo Teraz uruchom Pokaz-GIF.cmd.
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
