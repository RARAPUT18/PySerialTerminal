@echo off
REM 2. Create a venv (if missing), install dependencies, and run
if "%VENV_DIR%"=="" set VENV_DIR=venv

if not exist "%VENV_DIR%\Scripts\python.exe" (
    echo [+] Creating virtual environment: %VENV_DIR%
    python -m venv %VENV_DIR%
    attrib -h "%VENV_DIR%" /S /D
)

echo [+] Activating venv
call %VENV_DIR%\Scripts\activate.bat

echo [+] Updating pip
pip install --upgrade pip --quiet

if exist requirements.txt (
    echo [+] Installing dependencies
    pip install -r requirements.txt
) else (
    echo [!] requirements.txt not found
)

echo [+] Run
python main.py
