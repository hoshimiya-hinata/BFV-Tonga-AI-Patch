@echo off
chcp 65001 >nul
setlocal
set PYTHONUTF8=1
cd /d "%~dp0"
if exist "%~dp0runtime\pythonw.exe" (
    start "" "%~dp0runtime\pythonw.exe" gui\server.py %*
    exit /b 0
)
if exist "%~dp0runtime\python.exe" (
    start "" "%~dp0runtime\python.exe" gui\server.py %*
    exit /b 0
)
where pythonw >nul 2>&1
if not errorlevel 1 (
    start "" pythonw gui\server.py %*
    exit /b 0
)
where python >nul 2>&1
if not errorlevel 1 (
    start "" python gui\server.py %*
    exit /b 0
)
echo [Error] Python 3.10+ not found and bundled runtime is missing.
echo         Please download the win-x64 release zip from GitHub Releases.
pause
exit /b 1
