"""
Application icon and system tray icon.

`icon.png` in the project root is 2048×2048 (RGBA, ~2.5 MB),
so for the tray we prepare separate reduced pixmaps:
otherwise Qt would scale the image on every repaint of the icon.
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

# Tray icon sizes (logical pixels). 32 is the common tray,
# 64 is HiDPI/Retina.
TRAY_ICON_SIZES = (32, 64)

_app_icon: QIcon | None = None
_tray_icon: QIcon | None = None
_pixmap: QPixmap | None = None
_pixmap_loaded = False


def icon_path() -> Path:
    """Path to the icon file (may not exist)."""
    return ICON_PATH


def _load_pixmap() -> QPixmap | None:
    """Read icon.png once; None if the file does not exist
    or cannot be decoded."""
    global _pixmap, _pixmap_loaded
    if _pixmap_loaded:
        return _pixmap
    _pixmap_loaded = True
    if not ICON_PATH.exists():
        logger.warning("Icon file not found: %s", ICON_PATH)
        return None
    pixmap = QPixmap(str(ICON_PATH))
    if pixmap.isNull():
        logger.warning("Failed to decode icon: %s", ICON_PATH)
        return None
    _pixmap = pixmap
    return _pixmap


def load_app_icon() -> QIcon:
    """Window/application icon at full resolution (cached)."""
    global _app_icon
    if _app_icon is not None:
        return _app_icon
    if QApplication.instance() is None:
        # QPixmap cannot be created before QApplication;
        # simply return an empty icon
        logger.warning("Icon is loaded before QApplication is created")
        return QIcon()
    pixmap = _load_pixmap()
    icon = QIcon(pixmap) if pixmap is not None else QIcon()
    if icon.isNull():
        # Fallback: system theme, so the button/window
        # are not icon-less
        icon = QIcon.fromTheme("utilities-terminal")
    _app_icon = icon
    return icon


def load_tray_icon() -> QIcon:
    """Reduced icon for the system tray (cached)."""
    global _tray_icon
    if _tray_icon is not None:
        return _tray_icon
    if QApplication.instance() is None:
        logger.warning("Tray icon is loaded before QApplication is created")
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
    """Whether a system tray exists (in headless/no-panel
    environments: no)."""
    try:
        return QSystemTrayIcon.isSystemTrayAvailable()
    except Exception as e:  # noqa: BLE001
        logger.warning("Failed to check tray availability: %s", e)
        return False