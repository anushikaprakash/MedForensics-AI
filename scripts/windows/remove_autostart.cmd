@echo off
setlocal EnableExtensions

set "MF_SHORTCUT=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\MedForensics AI Demo.lnk"

if exist "%MF_SHORTCUT%" (
    del /F /Q "%MF_SHORTCUT%" >nul 2>&1
    if exist "%MF_SHORTCUT%" (
        echo ERROR: MedForensics autostart shortcut could not be removed.
        exit /b 1
    )
    echo MedForensics current-user autostart removed.
) else (
    echo MedForensics current-user autostart was not installed.
)
exit /b 0
