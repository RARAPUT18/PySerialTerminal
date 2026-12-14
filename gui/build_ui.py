"""Build .ui -> .py (PyQt6).

The GUI is written in PyQt6, so the main tool is `pyuic6`;
`pyside6-uic` is kept as a fallback. Paths are fixed: the file
`main_window.ui` lies next to this script, not in `gui/ui/`.
"""
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
UI = HERE / "main_window.ui"
PY = HERE / "ui_main_window.py"

if not UI.exists():
    raise SystemExit(f"Interface file not found: {UI}")

errors = []
for cmd in (["pyuic6", str(UI), "-o", str(PY)], ["pyside6-uic", str(UI), "-o", str(PY)]):
    try:
        subprocess.run(cmd, check=True)
    except FileNotFoundError:
        errors.append(f"{cmd[0]}: not found in PATH")
        continue
    except subprocess.CalledProcessError as e:
        errors.append(f"{cmd[0]}: {e}")
        continue
    print(f"Written: {PY}")
    break
else:
    raise SystemExit("Failed to build UI:\n  " + "\n  ".join(errors))
