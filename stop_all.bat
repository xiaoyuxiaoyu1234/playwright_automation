@echo off
echo ================================
echo   Stop All Services
echo ================================

echo.
echo Stopping Backend (port 8003)...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8003 ^| findstr LISTENING') do (
    echo Killing PID: %%a
    taskkill /F /PID %%a > nul 2>&1
)

echo.
echo Stopping Frontend (port 5173)...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :5173 ^| findstr LISTENING') do (
    echo Killing PID: %%a
    taskkill /F /PID %%a > nul 2>&1
)

echo.
echo ================================
echo   All services stopped
echo ================================
pause
