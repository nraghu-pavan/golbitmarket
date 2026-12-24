@echo off
setlocal EnableExtensions
title Trading Journal
cd /d "%~dp0"

echo.
echo  ===== Trading Journal =====
echo.

rem ---- 1. find a Python 3.11 - 3.14 ----
set "PY="
if exist ".venv\Scripts\python.exe" goto :have_venv
for %%V in (3.13 3.12 3.14 3.11) do (
  if not defined PY (
    py -%%V -c "import sys" >nul 2>&1 && set "PY=py -%%V"
  )
)
if not defined PY (
  python -c "import sys; sys.exit(0 if (3,11) <= sys.version_info[:2] <= (3,14) else 1)" >nul 2>&1 && set "PY=python"
)
if not defined PY (
  echo  Python 3.11 to 3.14 was not found.
  echo  Install Python 3.13 from https://www.python.org/downloads/windows/
  echo  and tick "Add python.exe to PATH" during setup. Then run start.bat again.
  pause
  exit /b 1
)
echo  Creating virtual environment with %PY% ...
%PY% -m venv .venv
if errorlevel 1 (
  echo  Could not create the virtual environment.
  pause
  exit /b 1
)

:have_venv
set "VPY=.venv\Scripts\python.exe"

rem ---- 2. install packages (only when requirements changed) ----
fc /b backend\requirements.txt .venv\installed-requirements.txt >nul 2>&1
if errorlevel 1 (
  echo  Installing Python packages, first run takes a minute ...
  "%VPY%" -m pip install --disable-pip-version-check -q --upgrade pip
  "%VPY%" -m pip install --disable-pip-version-check -q -r backend\requirements.txt
  if errorlevel 1 (
    echo.
    echo  Package install failed. Check your internet connection and try again.
    echo  If you are on a very new Python, install Python 3.13 and delete the .venv folder.
    pause
    exit /b 1
  )
  copy /y backend\requirements.txt .venv\installed-requirements.txt >nul
)

rem ---- 3. settings file ----
if not exist ".env" (
  copy .env.example .env >nul
  echo  Created .env - set INITIAL_OWNER_EMAIL and a strong ADMIN_PASSWORD for admin access.
)

if not exist "frontend\dist\index.html" (
  echo  The web app build is missing ^(frontend\dist^). Run dev.bat instead, or rebuild with:
  echo     cd frontend ^&^& npm install ^&^& npm run build
)

rem ---- 4. run ----
set "PORT=8000"
for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
  if /i "%%A"=="PORT" if not "%%B"=="" set "PORT=%%B"
)
echo.
echo  Opening http://127.0.0.1:%PORT%  ^(close this window to stop^)
echo.
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:%PORT%"
"%VPY%" backend\run.py
pause
