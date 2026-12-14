#!/usr/bin/env bash
# Install the application icon in the KDE/GNOME menu (for the user, without sudo).
#
# Why: without a .desktop file the desktop environment does not know that «Python
# Universal Terminal» is a separate application. All Python programs for it
# look the same (WM_CLASS python3), so the tray icon merges with other icons.
# The .desktop file with a unique name and StartupWMClass separates them.
#
# Usage: ./install_desktop.sh [--remove]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ID="pyserialterminal"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"
DESKTOP_FILE="$APPS_DIR/$APP_ID.desktop"

if [[ "${1:-}" == "--remove" ]]; then
    rm -f "$DESKTOP_FILE" "$ICONS_DIR/$APP_ID.png"
    echo "Removed: $DESKTOP_FILE"
    exit 0
fi

if [[ ! -f "$ROOT/icon.png" ]]; then
    echo "Not found $ROOT/icon.png" >&2
    exit 1
fi
if [[ ! -x "$ROOT/PySerialTerminal.sh" ]]; then
    echo "Launch script $ROOT/PySerialTerminal.sh not found or not executable" >&2
    exit 1
fi

mkdir -p "$APPS_DIR" "$ICONS_DIR"
cp "$ROOT/icon.png" "$ICONS_DIR/$APP_ID.png"

# Paths with spaces in .desktop are quoted.
q() { case "$1" in *[[:space:]]*) printf '"%s"' "$1" ;; *) printf '%s' "$1" ;; esac; }

cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Python Universal Terminal
GenericName=Terminal for serial ports and networks
Comment=Terminal for serial ports, TCP, UDP and SSH
Exec=$(q "$ROOT/PySerialTerminal.sh")
Path=$(q "$ROOT")
Icon=$APP_ID
Terminal=false
Categories=Utility;
Keywords=serial;terminal;uart;rs232;tcp;udp;ssh;
StartupNotify=true
StartupWMClass=$APP_ID
EOF

chmod +x "$ROOT/PySerialTerminal.sh"
update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
gtk-update-icon-cache -f -t "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor" >/dev/null 2>&1 || true

echo "Created: $DESKTOP_FILE"
echo "Icon:  $ICONS_DIR/$APP_ID.png"
echo "The application is now visible in the menu and in the tray as a separate program."
echo "If the icon in the tray is still generic — restart the session (log out/in)."