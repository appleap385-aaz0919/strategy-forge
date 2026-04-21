@echo off
REM Run API dev server (Windows)
setlocal
cd /d "%~dp0\.."
cd apps\api
call .venv\Scripts\activate.bat
uvicorn strategy_forge.main:app --reload --host 127.0.0.1 --port 8000
endlocal
