@echo off
setlocal
cd /d "%~dp0\.."
cd apps\api
call .venv\Scripts\activate.bat
pytest
endlocal
