"""Сборка .ui -> .py (PyQt6).

GUI написан на PyQt6, поэтому основной инструмент — `pyuic6`;
`pyside6-uic` оставлен как запасной вариант. Пути исправлены: файл
`main_window.ui` лежит рядом с этим скриптом, а не в `gui/ui/`.
"""
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
UI = HERE / "main_window.ui"
PY = HERE / "ui_main_window.py"

if not UI.exists():
    raise SystemExit(f"Не найден файл интерфейса: {UI}")

errors = []
for cmd in (["pyuic6", str(UI), "-o", str(PY)], ["pyside6-uic", str(UI), "-o", str(PY)]):
    try:
        subprocess.run(cmd, check=True)
    except FileNotFoundError:
        errors.append(f"{cmd[0]}: не найден в PATH")
        continue
    except subprocess.CalledProcessError as e:
        errors.append(f"{cmd[0]}: {e}")
        continue
    print(f"Written: {PY}")
    break
else:
    raise SystemExit("Не удалось собрать UI:\n  " + "\n  ".join(errors))
