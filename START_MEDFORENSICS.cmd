@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0SETUP_AND_RUN.ps1"
if errorlevel 1 (
  echo.
  echo MedForensics setup or startup failed. Review the message above.
  pause
)
endlocal

