"""App identity for the desktop.

Why it matters: when launched via `python3 main.py`, all Python programs
look the same to the desktop environment: the same WM_CLASS (`python3`),
the same application name, and no `.desktop` file. KDE Plasma and GNOME
treat such processes as one application and show a single tray icon —
our icon gets stuck to another Python's.

To keep the entry separate, the application must have a unique name:
the application name (WM_CLASS), the display name, and the `.desktop`
file name are set once before the window is created.
"""
from __future__ import annotations

# Short name: WM_CLASS, .desktop file name, key in settings.
APP_ID = "pyserialterminal"
# Human-readable name: window title, tray label and menu entry.
APP_DISPLAY_NAME = "Python Universal Terminal"
# Organization is needed for settings paths and for WM_CLASS.
APP_ORGANIZATION = "PySerialTerminal"
APP_VERSION = "1.0.0"


def setupApplicationIdentity(app) -> None:
    """Set a unique application name before the first window is created.

    Called right after QApplication is created: the application name and
    `.desktop` file must be set before any windows appear, otherwise
    the environment will remember the old (common to all Python) name.
    """
    app.setApplicationName(APP_ID)
    app.setApplicationDisplayName(APP_DISPLAY_NAME)
    app.setOrganizationName(APP_ORGANIZATION)
    app.setApplicationVersion(APP_VERSION)
    # Qt itself inserts this name into the tray and the taskbar.
    app.setDesktopFileName(APP_ID)
