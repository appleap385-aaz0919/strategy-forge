@echo off
REM StrategyForge — one-shot setup for Windows
setlocal

echo [1/4] Copying .env if missing...
if not exist ".env" copy ".env.example" ".env"

echo [2/4] Creating Python venv in apps\api...
cd apps\api
if not exist ".venv" python -m venv .venv
call .venv\Scripts\activate.bat

echo [3/4] Installing Python deps...
python -m pip install -U pip
pip install -e ".[dev]"

echo [4/4] Installing Node deps...
cd ..\..
where pnpm >nul 2>nul
if errorlevel 1 (
    echo pnpm not found. Installing globally via npm...
    call npm install -g pnpm
)
call pnpm install

echo.
echo Setup complete.
echo   Start API:  scripts\dev-api.bat
echo   Start Web:  scripts\dev-web.bat
endlocal
