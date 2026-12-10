"""Тесты иконки приложения и значка в системном трее (gui/tray_icon.py)."""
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
    # Идентичность нужна и в тестах: без неё трей/панель задач считают
    # приложение обычным python3.
    setupApplicationIdentity(app)
    yield app


def test_application_identity_is_unique(qapp):
    """Имя приложения отличается от общего «python3» — значок в трее отдельный."""
    assert qapp.applicationName() == APP_ID
    assert qapp.desktopFileName() == APP_ID
    assert qapp.applicationDisplayName() == APP_DISPLAY_NAME
    assert qapp.applicationName() != "python3"


def test_icon_file_exists():
    if not tray_icon.ICON_PATH.exists():
        pytest.skip(f"Файл иконки не найден: {tray_icon.ICON_PATH}")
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
    # 2048×2048 в трей не отдаём — только уменьшенные варианты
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
            # Имя значка уникально — среда не склеит его с чужим Python-приложением.
            assert win._tray.objectName() == f"{APP_ID}-tray"
        if win._tray is not None:
            # Если трей в системе есть — значок создан и меню заполнено
            texts = [a.text() for a in win._tray.contextMenu().actions() if a.text()]
            assert "Показать окно" in texts and "Выход" in texts
    finally:
        win.close()
        qapp.processEvents()