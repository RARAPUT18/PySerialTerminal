#!/usr/bin/env bash
# 3. Run with an existing venv (.venv or venv)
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
    echo "❌ Virtual environment not found (.venv / venv)."
    echo "   First, run: ./setup_and_run.sh"
    exit 1
fi

# There is no `implementation` key in pyvenv.cfg; the version is in `version_info`.
VENV_PY_VER="$(awk -F'=' '/^version(_info)?[[:space:]]*=/ {gsub(/^[[:space:]]+|[[:space:]]+$/, "", $2); print $2; exit}' "$VENV_DIR/pyvenv.cfg" 2>/dev/null)"
echo "▶ Activating venv: $VENV_DIR (Python: ${VENV_PY_VER:-?})"
# shellcheck source=/dev/null
source "$VENV_DIR/bin/activate"

echo "▶ Run the application"
exec python main.py
