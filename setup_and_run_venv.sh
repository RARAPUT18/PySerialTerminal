#!/usr/bin/env bash
# 2. Create a venv (if missing), install dependencies, and run
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

VENV_DIR="${VENV_DIR:-.venv}"

if [ ! -d "$VENV_DIR" ]; then
    echo "📦 Creating virtual environment: $VENV_DIR"
    python3 -m venv "$VENV_DIR"
fi

echo "▶ Activating venv"
# shellcheck source=/dev/null
source "$VENV_DIR/bin/activate"

echo "▶ Updating pip"
pip install --upgrade pip --quiet

if [ -f requirements.txt ]; then
    echo "📥 Installing dependencies from requirements.txt"
    pip install -r requirements.txt
else
    echo "⚠ requirements.txt not found"
fi

echo "▶ Run the application"
exec python main.py
