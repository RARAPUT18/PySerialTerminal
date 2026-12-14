"""Tests for the application icon and system tray icon (gui/tray_icon.py)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PyQt6")

from PyQt6.QtWidgets import QApplication

from app_info import APP_DISPLAY_NAME, APP_ID, setupApplicationIdentity
from gui import tray_icon


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    # Identity is needed in the tests: without it the
    # tray/taskbar treats the app as a plain python3.
    setupApplicationIdentity(app)
    yield app


def test_application_identity_is_unique(qapp):
    """The application name differs from the generic "python3",
    so the tray icon is separate."""
    assert qapp.applicationName() == APP_ID
    assert qapp.desktopFileName() == APP_ID
    assert qapp.applicationDisplayName() == APP_DISPLAY_NAME
    assert qapp.applicationName() != "python3"


def test_icon_file_exists():
    if not tray_icon.ICON_PATH.exists():
        pytest.skip(f"Icon file not found: {tray_icon.ICON_PATH}")
    assert tray_icon.icon_path().name == "icon.png"


def test_app_icon_is_loaded(qapp):
    icon = tray_icon.load_app_icon()
    assert not icon.isNull()
    sizes = [(s.width(), s.height()) for s in icon.availableSizes()]
    assert (2048, 2048) in sizes


def test_tray_icon_is_downscaled(qapp):
    icon = tray_icon.load_tray_icon()
    assert not icon.isNull()
    sizes = [(s.width(), s.height()) for s in icon.availableSizes()]
    # 2048×2048 is not given in the tray — only reduced variants
    assert sizes == [(size, size) for size in tray_icon.TRAY_ICON_SIZES]
    assert max(size for size, _ in sizes) <= 64


def test_icons_are_cached(qapp):
    assert tray_icon.load_app_icon() is tray_icon.load_app_icon()
    assert tray_icon.load_tray_icon() is tray_icon.load_tray_icon()


def test_main_window_uses_icon(qapp):
    from config import AppConfig
    from gui.main_window import MainWindow

    win = MainWindow(AppConfig(AppConfig.discover()))
    try:
        assert not win.windowIcon().isNull()
        assert win.windowTitle() == APP_DISPLAY_NAME
        assert win._trayTooltip().startswith(APP_DISPLAY_NAME)
        if win._tray is not None:
            # The icon name is unique — the environment does not
            # merge it with a foreign Python application.
            assert win._tray.objectName() == f"{APP_ID}-tray"
        if win._tray is not None:
            # If a tray exists in the system — the icon is created
            # and the menu is filled
            texts = [a.text() for a in win._tray.contextMenu().actions() if a.text()]
            assert "Show Window" in texts and "Exit" in texts
    finally:
        win.close()
        qapp.processEvents()