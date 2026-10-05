@echo off
REM 2. Создать venv (если нет), установить зависимости и запустить
if "%VENV_DIR%"=="" set VENV_DIR=venv

if not exist "%VENV_DIR%\Scripts\python.exe" (
    echo [+] Создаю виртуальное окружение: %VENV_DIR%
    python -m venv %VENV_DIR%
    attrib -h "%VENV_DIR%" /S /D
)

echo [+] Активирую venv
call %VENV_DIR%\Scripts\activate.bat

echo [+] Обновляю pip
pip install --upgrade pip --quiet

if exist requirements.txt (
    echo [+] Устанавливаю зависимости
    pip install -r requirements.txt
) else (
    echo [!] requirements.txt не найден
)

echo [+] Запуск
python main.py
