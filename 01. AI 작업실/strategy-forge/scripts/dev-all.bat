@echo off
REM Launch API + Web + Bridge in three separate windows — one command.
REM Each window's title shows what it runs, so you can close any one safely.
setlocal
cd /d "%~dp0\.."

echo [dev-all] Starting API (port 8000)...
start "StrategyForge API" cmd /k scripts\dev-api.bat

timeout /t 2 /nobreak >nul

echo [dev-all] Starting Web (port 3000)...
start "StrategyForge Web" cmd /k scripts\dev-web.bat

timeout /t 2 /nobreak >nul

echo [dev-all] Starting Bridge (port 8001)...
start "StrategyForge Bridge" cmd /k scripts\dev-bridge.bat

echo.
echo [dev-all] All three services launched in separate windows.
echo   API:    http://localhost:8000/health
echo   Web:    http://localhost:3000
echo   Bridge: http://127.0.0.1:8001/health
echo.
echo Close individual windows to stop specific services.
endlocal
