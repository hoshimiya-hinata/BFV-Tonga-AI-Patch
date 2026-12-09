@echo off
chcp 65001 >nul
setlocal
set PYTHONUTF8=1
cd /d "%~dp0"
set "PY_EXE=%~dp0runtime\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"
"%PY_EXE%" --version >nul 2>&1
if errorlevel 1 (
    echo [Error] Python 3.10+ not found and bundled runtime\python.exe is missing.
    echo         Please download the win-x64 release zip from GitHub Releases,
    echo         or install Python 3.10+ from https://www.python.org/
    echo.
    pause
    exit /b 1
)
"%PY_EXE%" scripts\patcher.py uninstall --friendly %*
echo.
pause
