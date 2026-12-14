@echo off
REM 3. Run with an existing venv (.venv or venv)
set VENV_DIR=
if exist venv\Scripts\python.exe set VENV_DIR=venv
if exist .venv\Scripts\python.exe set VENV_DIR=.venv

if "%VENV_DIR%"=="" (
    echo [!] Virtual environment not found (.venv / venv).
    echo     First, run: setup_and_run.bat
    exit /b 1
)

echo [+] Activating venv: %VENV_DIR%
call %VENV_DIR%\Scripts\activate.bat

echo [+] Run
python main.py
