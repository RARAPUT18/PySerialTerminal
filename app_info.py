"""Идентификация приложения для рабочего стола.

Зачем это нужно. При запуске через `python3 main.py` все Python-программы
выглядят для среды рабочего стола одинаково: один и тот же WM_CLASS
(`python3`), одно и то же имя приложения и нет своего `.desktop`-файла.
KDE Plasma и GNOME считают такие процессы одним приложением и показывают
один общий значок в трее — наш значок «слипается» со значком другой
Python-софтины.

Чтобы значок был отдельным, приложение должно назваться уникально:
имя приложения (WM_CLASS), отображаемое имя и имя `.desktop`-файла
задаются один раз до создания окна.
"""
from __future__ import annotations

# Короткое имя: WM_CLASS, имя .desktop-файла, ключ в настройках.
APP_ID = "pyserialterminal"
# Человеческое имя: заголовок окна, подпись в трее и в меню.
APP_DISPLAY_NAME = "Python Universal Terminal"
# Организация нужна для путей настроек и для WM_CLASS.
APP_ORGANIZATION = "PySerialTerminal"
APP_VERSION = "1.0.0"


def setupApplicationIdentity(app) -> None:
    """Задать уникальное имя приложения до создания первого окна.

    Вызывается сразу после создания QApplication: имя приложения и
    `.desktop`-файл должны быть выставлены до того, как появятся окна,
    иначе среда запомнит старое (общее для всех Python) имя.
    """
    app.setApplicationName(APP_ID)
    app.setApplicationDisplayName(APP_DISPLAY_NAME)
    app.setOrganizationName(APP_ORGANIZATION)
    app.setApplicationVersion(APP_VERSION)
    # Qt сам подставляет это имя в трей и в панель задач.
    app.setDesktopFileName(APP_ID)