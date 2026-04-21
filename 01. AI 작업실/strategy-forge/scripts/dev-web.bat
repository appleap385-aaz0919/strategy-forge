@echo off
REM Run Web dev server (Windows)
setlocal
cd /d "%~dp0\.."
call pnpm --filter @strategy-forge/web dev
endlocal
