"""
SEGGER RTT plugin (via pyOCD or direct access to JTAG memory).
Dependency: pyocd (pip install pyocd)
A real RTT requires a debugger + target; here we provide a stub / skeleton.
"""
from typing import Dict, Any
from plugin_base import BasePortInterface


class SeggerRttInterface(BasePortInterface):
    name = "SEGGER RTT"
    description = "SEGGER Real-Time Transfer (via pyOCD). Requires a debugger."

    parameters_schema = {
        "target":     {"label": "Target board", "type": "str", "default": "auto", "required": False},
        "frequency":  {"label": "SWD Frequency (kHz)", "type": "int", "default": 4000, "required": False},
        "rtt_up_id":  {"label": "RTT Up Buffer ID", "type": "int", "default": 0, "required": False},
    }

    def __init__(self):
        super().__init__()
        self._rtt = None

    def connect(self, params: Dict[str, Any]) -> bool:
        # TODO: real pyOCD RTT initialization
        # from pyocd.core.helpers import ConnectHelper
        # from pyocd.rtt import RTT
        # ...
        # Previously _connected was set to True here: the GUI showed
        # "Connected", although no data was transferred at all.
        raise NotImplementedError(
            "SEGGER RTT is not implemented (requires pyOCD + debugger + target)"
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
