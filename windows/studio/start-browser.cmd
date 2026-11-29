@echo off
setlocal
cd /d "%~dp0"
python launcher.py --browser %*
endlocal
