@echo off
setlocal
cd /d "%~dp0"
if not exist .env copy .env.example .env >nul
where docker >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Chua tim thay Docker. Cai Docker Desktop va khoi dong lai.
  pause
  exit /b 1
)
echo Khoi dong PostgreSQL + FastAPI OCR...
docker compose up -d --build
if errorlevel 1 (
  echo [ERROR] Khong khoi dong duoc. Kiem tra Docker Desktop va .env
  pause
  exit /b 1
)
echo.
echo Ung dung: http://127.0.0.1:8000
echo PostgreSQL: 127.0.0.1:5433
echo Hinh anh: storage\images
echo.
start "" http://127.0.0.1:8000
pause
