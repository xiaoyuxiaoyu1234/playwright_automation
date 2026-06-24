@echo off
echo ================================
echo   Short Drama Automation Tool
echo ================================
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch.ps1"
echo.
echo Press any key to exit...
pause > nul
