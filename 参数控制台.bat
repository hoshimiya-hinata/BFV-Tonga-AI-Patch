@echo off
set PYTHONUTF8=1
cd /d "%~dp0"
start "" pythonw gui\server.py
if errorlevel 1 python gui\server.py
