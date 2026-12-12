@echo off
setlocal EnableExtensions

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..\..") do set "MF_PROJECT_ROOT=%%~fI"
set "MF_VBS=%SCRIPT_DIR%start_medforensics_hidden.vbs"
set "MF_STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "MF_SHORTCUT=%MF_STARTUP_DIR%\MedForensics AI Demo.lnk"

if not exist "%MF_VBS%" (
    echo ERROR: Hidden launcher not found: "%MF_VBS%"
    exit /b 2
)

if not exist "%MF_STARTUP_DIR%" mkdir "%MF_STARTUP_DIR%" >nul 2>&1

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($env:MF_SHORTCUT); $shortcut.TargetPath = $env:WINDIR + '\System32\wscript.exe'; $shortcut.Arguments = '"' + $env:MF_VBS + '"'; $shortcut.WorkingDirectory = $env:MF_PROJECT_ROOT; $shortcut.Description = 'Start the local MedForensics AI professor demonstration'; $shortcut.Save()"
if errorlevel 1 (
    echo ERROR: The current-user startup shortcut could not be created.
    exit /b 1
)

if not exist "%MF_SHORTCUT%" (
    echo ERROR: Startup shortcut verification failed.
    exit /b 1
)

echo MedForensics current-user autostart installed.
echo Shortcut: "%MF_SHORTCUT%"
exit /b 0
