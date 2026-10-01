#!/usr/bin/env bash
# 3. Запуск с уже существующим venv (.venv или venv)
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

VENV_DIR=""
for candidate in .venv venv; do
    if [ -d "$candidate" ]; then
        VENV_DIR="$candidate"
        break
    fi
done

if [ -z "$VENV_DIR" ]; then
    echo "❌ Виртуальное окружение не найдено (.venv / venv)."
    echo "   Сначала запустите: ./setup_and_run.sh"
    exit 1
fi

echo "▶ Активирую venv: $VENV_DIR (Python: $(cat "$VENV_DIR/pyvenv.cfg" | grep ^implementation | cut -d' ' -f2- 2>/dev/null || echo '?'))"
# shellcheck source=/dev/null
source "$VENV_DIR/bin/activate"

echo "▶ Запуск приложения"
exec python main.py
