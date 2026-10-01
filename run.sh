#!/usr/bin/env bash
# 1. Запуск с системным Python (без venv)
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"
echo "▶ Запуск с системным Python: $(python3 --version)"
exec python3 main.py
