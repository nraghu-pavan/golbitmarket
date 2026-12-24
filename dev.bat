@echo off
rem Developer mode: API with auto-reload on :8000 and the React dev server on :5173.
rem Needs Node.js 20+ (https://nodejs.org). Run start.bat once first to create the Python environment.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run start.bat once first.
  pause
  exit /b 1
)
start "Journal API" cmd /k ".venv\Scripts\python.exe backend\run.py --reload"
cd frontend
if not exist node_modules call npm install
start "" cmd /c "timeout /t 4 /nobreak >nul & start http://localhost:5173"
call npm run dev
