@echo off
rem ===========================================================================
rem  RelayMind - one-click start (Windows)
rem
rem  Double-click this file. The first run sets everything up (2-5 minutes):
rem    1. finds Python 3.10 or newer
rem    2. creates backend\venv and frontend\.venv and installs the packages
rem    3. creates .env from .env.example and asks for your API keys
rem  Then (every run) it starts the backend and the frontend in two windows
rem  and opens http://localhost:8501 in your browser.
rem  To stop RelayMind, close the two windows it opened.
rem ===========================================================================
setlocal
cd /d "%~dp0"
title RelayMind launcher
echo.
echo  RelayMind - The expert leaves. The knowledge stays.
echo  ---------------------------------------------------
echo.

rem ---- 1. Python ------------------------------------------------------------
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1 && set "PY=python"
if not defined PY goto :no_python
echo  [1/4] Python found.

rem ---- 2. Virtual environments and packages ---------------------------------
call :ensure_venv "backend" "venv"
if errorlevel 1 goto :failed
call :ensure_venv "frontend" ".venv"
if errorlevel 1 goto :failed
echo  [2/4] Packages ready.

rem ---- 3. Settings (.env) ---------------------------------------------------
if exist ".env" goto :check_env
copy /y ".env.example" ".env" >nul
backend\venv\Scripts\python -c "import secrets,re,pathlib; p=pathlib.Path('.env'); t=p.read_text(encoding='utf-8'); p.write_text(re.sub(r'(?m)^JWT_SECRET=.*$', 'JWT_SECRET='+secrets.token_urlsafe(48), t), encoding='utf-8')"
echo.
echo  First run: a settings file (.env) was created.
echo  Notepad will open. Fill in OPENAI_API_KEY and HINDSIGHT_API_KEY,
echo  then SAVE and CLOSE Notepad to continue.
echo.
pause
start /wait notepad ".env"

:check_env
backend\venv\Scripts\python -c "from dotenv import dotenv_values as d; v=d('.env'); miss=[k for k in ('OPENAI_API_KEY','HINDSIGHT_API_KEY','HINDSIGHT_URL') if not (v.get(k) or '').strip()]; print('  Missing in .env: '+', '.join(miss)) if miss else None; raise SystemExit(1 if miss else 0)"
if errorlevel 1 goto :env_missing
echo  [3/4] Settings found.

rem ---- 4. Start backend and frontend ----------------------------------------
call :is_up "http://127.0.0.1:8000/health"
if not errorlevel 1 (
    echo        Backend is already running.
    goto :frontend
)
start "RelayMind backend - close to stop" /d "%~dp0backend" cmd /k venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
echo        Starting backend (http://127.0.0.1:8000) ...
set /a tries=0
:wait_backend
ping -n 3 127.0.0.1 >nul
call :is_up "http://127.0.0.1:8000/health"
if not errorlevel 1 goto :frontend
set /a tries+=1
if %tries% lss 45 goto :wait_backend
echo.
echo  The backend did not start. Look at the "RelayMind backend" window for the error
echo  (usually a wrong API key in .env, or port 8000 already in use).
goto :failed

:frontend
call :is_up "http://127.0.0.1:8501"
if not errorlevel 1 (
    echo        Frontend is already running.
    goto :open
)
start "RelayMind frontend - close to stop" /d "%~dp0frontend" cmd /k .venv\Scripts\python -m streamlit run app.py --server.port 8501 --server.headless true
echo        Starting frontend (http://localhost:8501) ...
set /a tries=0
:wait_frontend
ping -n 3 127.0.0.1 >nul
call :is_up "http://127.0.0.1:8501"
if not errorlevel 1 goto :open
set /a tries+=1
if %tries% lss 30 goto :wait_frontend
echo  The frontend is slow to start; opening the browser anyway.

:open
echo  [4/4] RelayMind is running.
start "" "http://localhost:8501"
echo.
echo  Opened http://localhost:8501 in your browser.
echo  Click "Try the demo" to explore. To stop RelayMind, close the two RelayMind windows.
echo.
ping -n 11 127.0.0.1 >nul
exit /b 0

rem ===========================================================================
:ensure_venv  folder venvname
rem Creates folder\venvname if it is missing or broken (for example copied from another
rem PC), and installs requirements.txt whenever it has changed since the last install.
set "VDIR=%~1\%~2"
if exist "%VDIR%\Scripts\python.exe" (
    "%VDIR%\Scripts\python.exe" -c "import sys" >nul 2>&1 || (
        echo        %VDIR% was made on another computer; rebuilding it ...
        rmdir /s /q "%VDIR%"
    )
)
if not exist "%VDIR%\Scripts\python.exe" (
    echo        Creating %VDIR% ...
    %PY% -m venv "%VDIR%" || exit /b 1
)
fc /b "%~1\requirements.txt" "%VDIR%\.installed-requirements.txt" >nul 2>&1 && exit /b 0
echo        Installing %~1 packages (first run takes a few minutes) ...
"%VDIR%\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r "%~1\requirements.txt" || exit /b 1
copy /y "%~1\requirements.txt" "%VDIR%\.installed-requirements.txt" >nul
exit /b 0

:is_up  url
backend\venv\Scripts\python -c "import urllib.request,sys; urllib.request.urlopen(sys.argv[1], timeout=2)" %1 >nul 2>&1
exit /b %errorlevel%

:no_python
echo  Python 3.10 or newer was not found.
echo  Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH",
echo  then run this file again.
goto :failed

:env_missing
echo.
echo  Please add the missing keys to the .env file in this folder, save it, and run this file again.
start "" notepad ".env"
goto :failed

:failed
echo.
echo  RelayMind could not start. See the message above.
pause
exit /b 1
