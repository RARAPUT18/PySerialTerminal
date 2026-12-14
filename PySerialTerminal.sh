#!/usr/bin/env bash
# 1. Run with system Python (without venv)
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"
echo "▶ Run with system Python: $(python3 --version)"
exec python3 main.py
