@echo off
setlocal
where pwsh.exe >nul 2>&1
if errorlevel 1 (
    echo PowerShell 7 is required. Install it, then run this launcher again.
    pause
    exit /b 1
)

pwsh.exe -NoProfile -File "%~dp0scripts\start.ps1" -OpenBrowser
if errorlevel 1 (
    echo VastuVidya could not start. See the error above.
    pause
    exit /b 1
)
