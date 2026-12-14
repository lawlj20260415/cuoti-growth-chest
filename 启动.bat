@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Cuoti Growth Chest - Launcher

REM Default: launch app.py directly with the windowless Python interpreter.
if "%~1"=="" goto launch

if "%~1"=="--console" goto console
if "%~1"=="--check" goto check

echo Usage: start.bat [--console ^| --check]
exit /b 0

:resolve
set "PY="
set "PYW="
if exist "%~dp0runtime\python.exe" (
    set "PY=%~dp0runtime\python.exe"
    set "PYW=%~dp0runtime\pythonw.exe"
)
if not defined PY (
    for /d %%D in ("%USERPROFILE%\.workbuddy\binaries\python\versions\*") do (
        if not defined PY if exist "%%~D\python.exe" if exist "%%~D\pythonw.exe" (
            set "PY=%%~D\python.exe"
            set "PYW=%%~D\pythonw.exe"
        )
    )
)
if not defined PY (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        echo "%%P" | findstr /i "WindowsApps" >nul || if not defined PY (
            set "PY=%%P"
            if exist "%%~dpPpythonw.exe" set "PYW=%%~dpPpythonw.exe"
        )
    )
)
exit /b 0

:launch
call :resolve
if not defined PYW (
    echo [ERROR] No usable Python runtime found.
    pause
    exit /b 1
)
start "" "%PYW%" "%~dp0app.py"
exit /b 0

:check
call :resolve
if not defined PY (
    echo [ERROR] No usable Python runtime found.
    pause
    exit /b 1
)
echo [OK] Python: %PY%
"%PY%" --version
if defined PYW echo [OK] Windowless: %PYW%
exit /b 0

:console
call :resolve
if not defined PY (
    echo [ERROR] No usable Python runtime found.
    pause
    exit /b 1
)
echo Starting with console. Close the window to stop.
"%PY%" app.py
pause
