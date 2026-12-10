"""
Иконка приложения и значок в системном трее.

`icon.png` в корне проекта — 2048×2048 (RGBA, ~2.5 МБ), поэтому для трея
готовим отдельные уменьшенные pixmap'ы: иначе Qt масштабировал бы картинку
на каждую перерисовку значка.
"""
from __future__ import annotations

import logging
from pathlib import Path

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import QApplication, QSystemTrayIcon

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ICON_PATH = PROJECT_ROOT / "icon.png"

# Размеры значка в трее (логические пиксели). 32 — обычный трей,
# 64 — HiDPI/Retina.
TRAY_ICON_SIZES = (32, 64)

_app_icon: QIcon | None = None
_tray_icon: QIcon | None = None
_pixmap: QPixmap | None = None
_pixmap_loaded = False


def icon_path() -> Path:
    """Путь к файлу иконки (может не существовать)."""
    return ICON_PATH


def _load_pixmap() -> QPixmap | None:
    """Читает icon.png один раз; None, если файла нет или он не декодируется."""
    global _pixmap, _pixmap_loaded
    if _pixmap_loaded:
        return _pixmap
    _pixmap_loaded = True
    if not ICON_PATH.exists():
        logger.warning("Файл иконки не найден: %s", ICON_PATH)
        return None
    pixmap = QPixmap(str(ICON_PATH))
    if pixmap.isNull():
        logger.warning("Не удалось декодировать иконку: %s", ICON_PATH)
        return None
    _pixmap = pixmap
    return _pixmap


def load_app_icon() -> QIcon:
    """Иконка окна и приложения в полном разрешении (кэшируется)."""
    global _app_icon
    if _app_icon is not None:
        return _app_icon
    if QApplication.instance() is None:
        # QPixmap нельзя создавать до QApplication — просто отдаём пустую иконку
        logger.warning("Иконка загружается до создания QApplication")
        return QIcon()
    pixmap = _load_pixmap()
    icon = QIcon(pixmap) if pixmap is not None else QIcon()
    if icon.isNull():
        # Запасной вариант — системная тема, чтобы кнопка/окно не были без иконки
        icon = QIcon.fromTheme("utilities-terminal")
    _app_icon = icon
    return icon


def load_tray_icon() -> QIcon:
    """Уменьшенная иконка для системного трея (кэшируется)."""
    global _tray_icon
    if _tray_icon is not None:
        return _tray_icon
    if QApplication.instance() is None:
        logger.warning("Иконка трея загружается до создания QApplication")
        return QIcon()
    pixmap = _load_pixmap()
    if pixmap is None:
        _tray_icon = load_app_icon()
        return _tray_icon
    icon = QIcon()
    for size in TRAY_ICON_SIZES:
        scaled = pixmap.scaled(
            QSize(size, size),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        icon.addPixmap(scaled)
    _tray_icon = icon
    return icon


def is_tray_available() -> bool:
    """Есть ли в системе трей (в headless/без панели — нет)."""
    try:
        return QSystemTrayIcon.isSystemTrayAvailable()
    except Exception as e:  # noqa: BLE001
        logger.warning("Не удалось проверить доступность трея: %s", e)
        return False