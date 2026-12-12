@echo off
setlocal
cd /d "%~dp0"
if not exist .env copy .env.example .env >nul
if not exist .venv (py -3 -m venv .venv)
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
if errorlevel 1 (pause & exit /b 1)
docker compose up -d db
if errorlevel 1 (pause & exit /b 1)
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
pause
