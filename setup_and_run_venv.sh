#!/usr/bin/env bash
# 2. Создать venv (если нет), установить зависимости и запустить
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

VENV_DIR="${VENV_DIR:-.venv}"

if [ ! -d "$VENV_DIR" ]; then
    echo "📦 Создаю виртуальное окружение: $VENV_DIR"
    python3 -m venv "$VENV_DIR"
fi

echo "▶ Активирую venv"
# shellcheck source=/dev/null
source "$VENV_DIR/bin/activate"

echo "▶ Обновляю pip"
pip install --upgrade pip --quiet

if [ -f requirements.txt ]; then
    echo "📥 Устанавливаю зависимости из requirements.txt"
    pip install -r requirements.txt
else
    echo "⚠ requirements.txt не найден"
fi

echo "▶ Запуск приложения"
exec python main.py
