"""
TCP client plugin.
"""
import select
import socket
from typing import Dict, Any
from plugin_base import BasePortInterface


class TcpInterface(BasePortInterface):
    name = "TCP"
    description = "TCP-сокет (клиент)"

    parameters_schema = {
        "host":    {"label": "Host", "type": "str", "default": "127.0.0.1", "required": True},
        "port":    {"label": "Port", "type": "int", "default": 12345, "required": True},
        "timeout": {"label": "Timeout (s)", "type": "float", "default": 2.0, "required": False},
    }

    def __init__(self):
        super().__init__()
        self._sock: socket.socket | None = None

    def connect(self, params: Dict[str, Any]) -> bool:
        self.disconnect()
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.settimeout(float(params.get("timeout", 2.0)))
        self._sock.connect((params["host"], int(params["port"])))
        self._connected = True
        return True

    def disconnect(self) -> None:
        if self._sock:
            try:
                self._sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self._sock.close()
        self._sock = None
        self._connected = False

    def read(self, size: int = 4096) -> bytes:
        if not self._sock:
            return b""
        try:
            ready, _, _ = select.select([self._sock], [], [], 0)
            if ready:
                return self._sock.recv(size)
        except (BlockingIOError, OSError):
            pass
        return b""

    def write(self, data: bytes) -> int:
        if not self._sock:
            return 0
        try:
            self._sock.sendall(data)
            return len(data)
        except (BlockingIOError, OSError):
            return 0

    def available(self) -> int:
        # TCP stream: используем select для проверки可读ности
        if not self._sock:
            return 0
        try:
            ready, _, _ = select.select([self._sock], [], [], 0)
            return len(ready)
        except OSError:
            return -1
