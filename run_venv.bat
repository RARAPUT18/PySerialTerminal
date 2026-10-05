@echo off
REM 3. Запуск с уже существующим venv (.venv или venv)
set VENV_DIR=
if exist venv\Scripts\python.exe set VENV_DIR=venv
if exist .venv\Scripts\python.exe set VENV_DIR=.venv

if "%VENV_DIR%"=="" (
    echo [!] Виртуальное окружение не найдено (.venv / venv).
    echo     Сначала запустите: setup_and_run.bat
    exit /b 1
)

echo [+] Активирую venv: %VENV_DIR%
call %VENV_DIR%\Scripts\activate.bat

echo [+] Запуск
python main.py
