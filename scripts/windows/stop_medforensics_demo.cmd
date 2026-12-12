@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..\..") do set "PROJECT_ROOT=%%~fI"

call :stop_listener 5077 MedForensics

2>nul rmdir "%PROJECT_ROOT%\logs\startup\.launcher.lock"
exit /b 0

:stop_listener
set "TARGET_PORT=%~1"
set "SERVICE_NAME=%~2"
set "STOPPED=0"
for /f "tokens=2,4,5" %%A in ('netstat -ano -p tcp ^| findstr /C:"LISTENING"') do (
    echo(%%A| findstr /E /L /C:":%~1" >nul 2>&1
    if !errorlevel! EQU 0 (
        taskkill /PID %%C /T /F >nul 2>&1
        if !errorlevel! EQU 0 set "STOPPED=1"
    )
)
if "!STOPPED!"=="1" (
    echo !SERVICE_NAME! stopped
) else (
    echo !SERVICE_NAME! was not running on port !TARGET_PORT!
)
exit /b 0
