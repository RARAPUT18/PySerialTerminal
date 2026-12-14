"""
Python Universal Terminal — entry point.
Runs the program logic.
"""
import sys
import logging
import logging.config
import yaml
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# Configure logging from YAML
LOGGING_YAML = Path(__file__).resolve().parent / "config" / "logging.yaml"
if LOGGING_YAML.exists():
    try:
        with open(LOGGING_YAML, "r", encoding="utf-8") as f:
            logging.config.dictConfig(yaml.safe_load(f))
    except Exception:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
else:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

from PyQt6.QtWidgets import QApplication
from app_info import setupApplicationIdentity
from config import AppConfig
from gui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    # Unique name so the tray does not group us with other Python programs.
    setupApplicationIdentity(app)
    config = AppConfig(AppConfig.discover())
    win = MainWindow(config)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
