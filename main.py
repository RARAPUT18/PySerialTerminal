"""
Python Universal Terminal — точка входа.
Запуск логики программы.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PyQt6.QtWidgets import QApplication
from config import AppConfig
from gui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    config = AppConfig(AppConfig.discover())
    win = MainWindow(config)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
