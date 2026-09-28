"""
UDP plugin (connectionless).
"""
import select
import socket
import logging
from typing import Dict, Any
from plugin_base import BasePortInterface

logger = logging.getLogger(__name__)


class UdpInterface(BasePortInterface):
    name = "UDP"
    description = "UDP сокет"

    parameters_schema = {
        "local_port": {"label": "Local Port", "type": "int", "default": 12345, "required": True},
        "remote_host": {"label": "Remote Host", "type": "str", "default": "127.0.0.1", "required": False},
        "remote_port": {"label": "Remote Port", "type": "int", "default": 12346, "required": False},
    }

    def __init__(self):
        super().__init__()
        self._sock: socket.socket | None = None

    def connect(self, params: Dict[str, Any]) -> bool:
        self.disconnect()
        self._params = params
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self._sock.bind(("0.0.0.0", int(params["local_port"])))
        except OSError as e:
            logger.error("UDP bind failed on port %s: %s", params["local_port"], e)
            self._sock.close()
            self._sock = None
            return False
        self._connected = True
        return True

    def disconnect(self) -> None:
        if self._sock:
            self._sock.close()
        self._sock = None
        self._connected = False

    def read(self, size: int = 4096) -> bytes:
        if not self._sock:
            return b""
        try:
            data, _ = self._sock.recvfrom(size)
            return data
        except (BlockingIOError, OSError):
            return b""

    def write(self, data: bytes) -> int:
        if not self._sock:
            return 0
        p = getattr(self, "_params", {})
        self._sock.sendto(data, (p.get("remote_host", "127.0.0.1"), int(p.get("remote_port", 12346))))
        return len(data)

    def available(self) -> int:
        if not self._sock:
            return 0
        try:
            ready, _, _ = select.select([self._sock], [], [], 0)
            return len(ready)
        except OSError:
            return 0
