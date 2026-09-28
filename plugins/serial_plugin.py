"""
Serial (RS-232 / UART) плагин.
Зависимость: pyserial (pip install pyserial)
"""
import serial
import logging
from serial.tools import list_ports
from typing import Dict, Any
from plugin_base import BasePortInterface

logger = logging.getLogger(__name__)

try:
    import fcntl
    import termios
    _HAVE_TERMIOS = True
except ImportError:
    _HAVE_TERMIOS = False


class SerialInterface(BasePortInterface):
    name = "Serial"
    description = "RS-232 / UART через pyserial"

    parameters_schema = {
        "port":    {"label": "COM-порт", "type": "str", "default": "", "required": True},
        "baudrate": {"label": "Baudrate", "type": "int", "default": 115200, "required": True},
        "bytesize": {"label": "Data bits", "type": "combo", "default": 8,
                     "options": [5, 6, 7, 8], "required": False},
        "parity":  {"label": "Parity", "type": "combo", "default": "N",
                    "options": ["N", "E", "O", "M", "S"], "required": False},
        "stopbits": {"label": "Stop bits", "type": "combo", "default": 1,
                     "options": [1, 1.5, 2], "required": False},
        "timeout": {
            "label": "Read timeout (s)",
            "description": "Max time to wait for data per read: 0=non-blocking, 1.0=default, None=block until full request",
            "type": "float",
            "default": 1.0,
            "required": False,
        },
    }

    def __init__(self):
        super().__init__()
        self._ser: serial.Serial | None = None

    def connect(self, params: Dict[str, Any]) -> bool:
        self.disconnect()
        self._ser = serial.Serial(
            port=params["port"],
            baudrate=int(params.get("baudrate", 115200)),
            bytesize=int(params.get("bytesize", 8)),
            parity=params.get("parity", "N"),
            stopbits=float(params.get("stopbits", 1)),
            timeout=float(params.get("timeout", 1.0)),
        )
        # Отключаем локальное эхо на serial-порту
        if _HAVE_TERMIOS and self._ser.is_open:
            try:
                fd = self._ser.fileno()
                attr = termios.tcgetattr(fd)
                attr[3] = attr[3] & ~termios.ECHO
                termios.tcsetattr(fd, termios.TCSANOW, attr)
            except Exception:
                pass
        self._connected = True
        return True

    def disconnect(self) -> None:
        if self._ser and self._ser.is_open:
            self._ser.close()
        self._ser = None
        self._connected = False

    def read(self, size: int = 4096) -> bytes:
        if not self._ser or not self._ser.is_open:
            return b""
        return self._ser.read(size) if self._ser.in_waiting else b""

    def write(self, data: bytes) -> int:
        if not self._ser or not self._ser.is_open:
            return 0
        return self._ser.write(data)

    def available(self) -> int:
        if not self._ser or not self._ser.is_open:
            return 0
        return self._ser.in_waiting

    @staticmethod
    def list_ports() -> list[str]:
        return [p.device for p in list_ports.comports()]

    @staticmethod
    def listPorts() -> list[str]:
        """camelCase alias for list_ports."""
        return SerialInterface.list_ports()
