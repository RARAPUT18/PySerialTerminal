#!/usr/bin/env bash
# Установка значка приложения в меню KDE/GNOME (для пользователя, без sudo).
#
# Зачем: без .desktop-файла среда рабочего стола не знает, что «Python
# Universal Terminal» — отдельное приложение. Все Python-программы для неё
# выглядят одинаково (WM_CLASS python3), поэтому значок в трее сливается с
# чужими. Файл .desktop с уникальным именем и StartupWMClass это разделяет.
#
# Использование: ./install_desktop.sh [--remove]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ID="pyserialterminal"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"
DESKTOP_FILE="$APPS_DIR/$APP_ID.desktop"

if [[ "${1:-}" == "--remove" ]]; then
    rm -f "$DESKTOP_FILE" "$ICONS_DIR/$APP_ID.png"
    echo "Удалено: $DESKTOP_FILE"
    exit 0
fi

if [[ ! -f "$ROOT/icon.png" ]]; then
    echo "Не найден $ROOT/icon.png" >&2
    exit 1
fi
if [[ ! -x "$ROOT/PySerialTerminal.sh" ]]; then
    echo "Файл запуска $ROOT/PySerialTerminal.sh не найден или не исполняемый" >&2
    exit 1
fi

mkdir -p "$APPS_DIR" "$ICONS_DIR"
cp "$ROOT/icon.png" "$ICONS_DIR/$APP_ID.png"

# Пути с пробелами в .desktop берутся в кавычки.
q() { case "$1" in *[[:space:]]*) printf '"%s"' "$1" ;; *) printf '%s' "$1" ;; esac; }

cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Python Universal Terminal
GenericName=Terminal for serial ports and networks
Comment=Терминал для последовательных портов, TCP, UDP и SSH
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

echo "Создано: $DESKTOP_FILE"
echo "Значок:  $ICONS_DIR/$APP_ID.png"
echo "Теперь приложение видно в меню и в трее как отдельная программа."
echo "Если значок в трее всё ещё общий — перезапустите сеанс (выйти/войти)."