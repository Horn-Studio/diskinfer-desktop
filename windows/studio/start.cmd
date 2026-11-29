@echo off
setlocal
cd /d "%~dp0"
echo Starting diskinfer Windows...
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3 not found in PATH.
  pause
  exit /b 1
)
python launcher.py %*
if errorlevel 1 (
  echo.
  echo Launcher exited with error.
  pause
)
endlocal
