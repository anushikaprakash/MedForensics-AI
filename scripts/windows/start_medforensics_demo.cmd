@echo off
setlocal EnableExtensions EnableDelayedExpansion

rem MedForensics AI local launcher.
rem Meridian Digital Twin has been retired from the normal runtime. This
rem launcher starts only the MedForensics application on port 5077.
rem This file deliberately uses the project virtual environment directly.

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..\..") do set "PROJECT_ROOT=%%~fI"
set "PYTHON=%PROJECT_ROOT%\.venv\Scripts\python.exe"
set "LOG_DIR=%PROJECT_ROOT%\logs\startup"
set "MED_LOG=%LOG_DIR%\medforensics_startup.log"
set "LAUNCHER_LOG=%LOG_DIR%\launcher.log"
set "LOCK_DIR=%LOG_DIR%\.launcher.lock"
set "MED_HEALTH=http://127.0.0.1:5077/health"
set "APP_URL=http://127.0.0.1:5077/"
set "MAX_READY_ATTEMPTS=60"
set "PYTHONUNBUFFERED=1"
set "FLASK_DEBUG=0"
if not defined MFAI_ENABLED set "MFAI_ENABLED=true"
if not defined MFAI_MODEL_VERSION set "MFAI_MODEL_VERSION=v3"
if not defined FINAL_DEMO_ENABLED set "FINAL_DEMO_ENABLED=true"

if not exist "%LOG_DIR%" mkdir "%LOG_DIR%" >nul 2>&1

if not exist "%PYTHON%" (
    >>"%MED_LOG%" echo [%date% %time%] ERROR: Virtual-environment Python was not found at "%PYTHON%".
    exit /b 2
)

rem An atomic directory prevents two launchers racing before either port opens.
rem A second invocation waits briefly for the first one, then exits without
rem opening another browser tab. A stale lock is reclaimed after the wait.
2>nul mkdir "%LOCK_DIR%"
if errorlevel 1 (
    >>"%LAUNCHER_LOG%" echo [%date% %time%] Another launcher invocation is active; waiting for MedForensics readiness.
    call :wait_existing_launcher
    if not errorlevel 1 exit /b 0
    2>nul rmdir "%LOCK_DIR%"
    2>nul mkdir "%LOCK_DIR%"
    if errorlevel 1 exit /b 0
)

cd /d "%PROJECT_ROOT%"
if errorlevel 1 (
    >>"%MED_LOG%" echo [%date% %time%] ERROR: Could not enter project directory "%PROJECT_ROOT%".
    goto :failure
)

>>"%LAUNCHER_LOG%" echo [%date% %time%] Launcher started from "%PROJECT_ROOT%".

set "MED_INITIAL_READY=0"
call :http_ready "%MED_HEALTH%"
if not errorlevel 1 set "MED_INITIAL_READY=1"

call :port_listening 5077
if errorlevel 1 (
    >>"%MED_LOG%" echo.
    >>"%MED_LOG%" echo [%date% %time%] Starting MedForensics with "%PYTHON%" -B run.py
    start "MedForensics AI" /B "%PYTHON%" -B run.py 1>>"%MED_LOG%" 2>&1
) else (
    >>"%LAUNCHER_LOG%" echo [%date% %time%] Port 5077 is already listening; no duplicate MedForensics process was started.
)

call :wait_medforensics_http
if errorlevel 1 (
    >>"%LAUNCHER_LOG%" echo [%date% %time%] ERROR: MedForensics did not return HTTP 200. The real process output is in "%MED_LOG%".
    goto :failure
)
>>"%LAUNCHER_LOG%" echo [%date% %time%] MedForensics HTTP readiness check passed.

rem Only the invocation that actually had to wait for/start MedForensics opens
rem the normal unified dashboard. Re-running while healthy opens no duplicate tab.
if "%MED_INITIAL_READY%"=="0" (
    >>"%LAUNCHER_LOG%" echo [%date% %time%] Opening %APP_URL% in the default browser.
    start "" "%APP_URL%"
) else (
    >>"%LAUNCHER_LOG%" echo [%date% %time%] MedForensics was already healthy; browser launch skipped.
)

goto :success

:port_listening
netstat -ano -p tcp | findstr /R /C:":%~1 .*LISTENING" >nul 2>&1
if errorlevel 1 exit /b 1
exit /b 0

:http_ready
"%PYTHON%" -B -c "import sys, urllib.request; response = urllib.request.urlopen(sys.argv[1], timeout=2); raise SystemExit(0 if response.status == 200 else 1)" "%~1" >nul 2>&1
exit /b %errorlevel%

:wait_existing_launcher
set /a "READY_INDEX=0"
:wait_existing_launcher_loop
set /a "READY_INDEX+=1"
call :http_ready "%MED_HEALTH%"
if not errorlevel 1 exit /b 0
if !READY_INDEX! GEQ 20 exit /b 1
timeout /t 1 /nobreak >nul 2>&1
goto :wait_existing_launcher_loop

:wait_medforensics_http
set /a "READY_INDEX=0"
:wait_medforensics_http_loop
set /a "READY_INDEX+=1"
call :http_ready "%MED_HEALTH%"
if not errorlevel 1 exit /b 0
if !READY_INDEX! GEQ %MAX_READY_ATTEMPTS% exit /b 1
timeout /t 1 /nobreak >nul 2>&1
goto :wait_medforensics_http_loop

:failure
>>"%LAUNCHER_LOG%" echo [%date% %time%] Launcher finished with an error. Review the service logs.
2>nul rmdir "%LOCK_DIR%"
exit /b 1

:success
>>"%LAUNCHER_LOG%" echo [%date% %time%] Launcher completed successfully.
2>nul rmdir "%LOCK_DIR%"
exit /b 0
