"""
SEGGER RTT plugin (через pyOCD или прямой доступ к JTAG memory).
Зависимость: pyocd (pip install pyocd)
Реальный RTT требует отладчик + target. Здесь — заглушка / skeleton.
"""
from typing import Dict, Any
from plugin_base import BasePortInterface


class SeggerRttInterface(BasePortInterface):
    name = "SEGGER RTT"
    description = "SEGGER Real-Time Transfer (через pyOCD). Требует отладчик."

    parameters_schema = {
        "target":     {"label": "Target board", "type": "str", "default": "auto", "required": False},
        "frequency":  {"label": "SWD Frequency (kHz)", "type": "int", "default": 4000, "required": False},
        "rtt_up_id":  {"label": "RTT Up Buffer ID", "type": "int", "default": 0, "required": False},
    }

    def __init__(self):
        super().__init__()
        self._rtt = None

    def connect(self, params: Dict[str, Any]) -> bool:
        # TODO: реальная инициализация pyOCD RTT
        # from pyocd.core.helpers import ConnectHelper
        # from pyocd.rtt import RTT
        # ...
        # Раньше здесь выставлялся _connected = True: GUI показывал
        # «Подключено», хотя передачи данных нет вообще.
        raise NotImplementedError(
            "SEGGER RTT пока не реализован (нужен pyOCD + отладчик + target)"
        )

    def disconnect(self) -> None:
        self._rtt = None
        self._connected = False

    def read(self, size: int = 4096) -> bytes:
        if not self._rtt:
            return b""
        # buffer = self._rtt.read_down_buffers[...].read(size)
        return b""

    def write(self, data: bytes) -> int:
        if not self._rtt:
            return 0
        return 0

    def available(self) -> int:
        return 0
