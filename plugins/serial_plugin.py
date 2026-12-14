"""
Serial port transport plugin (uses pyserial).
"""
import logging
import os

import serial

from plugin_base import BasePortInterface

logger = logging.getLogger(__name__)

# termios is available only on POSIX; on Windows the plugin must be
# importable, but echo correction is simply not performed.
try:  # pragma: no cover - depends on OS
    import termios
except ImportError:  # pragma: no cover
    termios = None

# Maximum write timeout for the port. Limited so the GUI does not
# freeze if the device stops reading data.
DEFAULT_WRITE_TIMEOUT = 1.0


def _to_int(value, default: int) -> int:
    """Parameters from UI/YAML arrive as strings — convert to int."""
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def _to_float(value, default: float) -> float:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return default


class SerialInterface(BasePortInterface):
    name = "Serial"

    parameters_schema = {
        "port": {"type": "str", "default": "/dev/ttyUSB0", "label": "Port", "required": True},
        "baudrate": {"type": "int", "default": 115200, "label": "Baudrate", "options": [9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600]},
        "bytesize": {"type": "str", "default": "8", "label": "Data bits", "options": ["5", "6", "7", "8"]},
        "parity": {"type": "str", "default": "N", "label": "Parity", "options": ["N", "E", "O", "M", "S"]},
        "stopbits": {"type": "str", "default": "1", "label": "Stop bits", "options": ["1", "1.5", "2"]},
        "timeout": {"type": "float", "default": 1.0, "label": "Read timeout (s)"},
    }

    def __init__(self):
        # Without super().__init__() there was no self._connected → on_stop() crashed
        super().__init__()
        self._ser = None

    @staticmethod
    def listPorts() -> list:
        """List of available serial ports (for the GUI dropdown)."""
        try:
            from serial.tools import list_ports
            return [p.device for p in list_ports.comports()]
        except Exception as e:  # noqa: BLE001
            logger.warning("serial list_ports failed: %s", e)
            return []

    def connect(self, params: dict) -> bool:
        port = params.get("port", "/dev/ttyUSB0")
        timeout = _to_float(params.get("timeout", 1.0), 1.0)
        try:
            self._ser = serial.Serial(
                port=port,
                baudrate=_to_int(params.get("baudrate", 115200), 115200),
                bytesize=_to_int(params.get("bytesize", 8), 8),
                parity=str(params.get("parity", "N") or "N").strip().upper(),
                stopbits=_to_float(params.get("stopbits", 1), 1.0),
                timeout=timeout,
                write_timeout=DEFAULT_WRITE_TIMEOUT,
                exclusive=True,
            )
            # Disable local echo so sent data is not duplicated.
            if termios is not None:
                try:
                    attr = termios.tcgetattr(self._ser.fd)
                    # index 3 = lflags; ECHO = 0o10
                    attr[3] = attr[3] & ~termios.ECHO
                    termios.tcsetattr(self._ser.fd, termios.TCSANOW, attr)
                except termios.error:
                    pass
            self._connected = True
            return True
        except (OSError, serial.SerialException) as e:
            logger.error("serial connect failed: %s", e)
            self._ser = None
            self._connected = False
            raise

    def disconnect(self):
        self._connected = False
        if self._ser:
            try:
                self._ser.close()
            except Exception:
                pass
            self._ser = None

    def read(self, size: int = 4096) -> bytes:
        """Non-blocking read: returns only the bytes already available.

        Previously read(size) was called with a timeout: pyserial waited
        until size bytes accumulated (or the timeout expired), and the
        GUI froze for ~1 s after sending a command until the full
        response arrived. Now we read exactly in_waiting bytes — the
        call always returns immediately.
        """
        ser = self._ser
        if ser is None or not getattr(ser, "is_open", False):
            return b""
        try:
            available = ser.in_waiting
            if available <= 0:
                return b""
            return ser.read(min(size, available))
        except (OSError, serial.SerialException) as e:
            logger.warning("serial read failed: %s", e)
            self.disconnect()
            return b""

    def write(self, data: bytes) -> int:
        """Send with a limited timeout (does not block the GUI forever)."""
        ser = self._ser
        if ser is None or not getattr(ser, "is_open", False) or not data:
            return 0
        try:
            return ser.write(data)
        except serial.SerialTimeoutException:
            logger.warning("serial write timeout (%d bytes)", len(data))
            return 0
        except (OSError, serial.SerialException) as e:
            logger.warning("serial write failed: %s", e)
            self.disconnect()
            return 0

    def available(self) -> int:
        if not self._ser or not self._ser.is_open:
            return 0
        try:
            return self._ser.in_waiting
        except (OSError, serial.SerialException) as e:
            logger.warning("serial available failed: %s", e)
            return 0

    @property
    def is_connected(self) -> bool:
        return self._ser is not None and self._ser.is_open
