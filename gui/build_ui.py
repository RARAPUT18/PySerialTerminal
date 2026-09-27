"""Сборка .ui -> .py через pyside6-uic или pyuic6."""
import subprocess
import sys
from pathlib import Path

UI = Path(__file__).parent / "ui" / "main_window.ui"
PY = Path(__file__).parent / "ui" / "ui_main_window.py"

cmd = ["pyside6-uic", str(UI), "-o", str(PY)]
try:
    subprocess.run(cmd, check=True)
except FileNotFoundError:
    # fallback на pyuic6
    subprocess.run(["pyuic6", str(UI), "-o", str(PY)], check=True)
print(f"Written: {PY}")
