# Python Universal Terminal

A universal terminal for serial ports, TCP, UDP, SSH and others connections.

## Features

- **Transports** (plugins in `plugins/`, all implementing `BasePortInterface`):
  - Ready for use:
    - Serial (USART, RS232, etc)
    - TCP client
    - TCP server
    - SSH
  - Not tested:
    - UDP (connectionless)
  - Don't realize:
    - SSH Serial (SSH to a device + direct `/dev/tty*` access)
    - SEGGER RTT (stub/skeleton; a real RTT needs pyOCD, a debugger and a target)


## Requirements

- Python 3.10+ (3.11+ recommended)
- PyQt6, pyserial, paramiko, PyYAML, pyocd, textual
  (`pip install -r requirements.txt`)

## Running

| Script | Purpose |
| --- | --- |
| `run.sh`, `PySerialTerminal.sh` | Run with the system Python (no venv) |
| `run_venv.sh` | Run with an existing venv (`.venv` or `venv`) |
| `setup_and_run.sh`, `setup_and_run_venv.sh` | Create the venv if missing, install dependencies, run |
| `run.bat`, `run_venv.bat`, `setup_and_run.bat` | Same, for Windows |
| `./install_desktop.sh [--remove]` | Install/remove the `.desktop` entry and icon (KDE/GNOME) |

Usage:

- GUI: `python main.py`

