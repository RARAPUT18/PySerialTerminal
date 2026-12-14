"""
TCP client plugin.
"""
import select
import socket
from typing import Dict, Any
from plugin_base import BasePortInterface


class TcpInterface(BasePortInterface):
    name = "TCP"
    description = "TCP socket (client)"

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
                data = self._sock.recv(size)
                if not data:
                    self.disconnect()
                return data
        except ConnectionResetError:
            self.disconnect()
            return b""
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
        # TCP stream: number of bytes in the kernel buffer (without
        # extracting them).
        # Previously it returned len(ready) — 0/1, which is not a byte count.
        if not self._sock:
            return 0
        try:
            ready, _, _ = select.select([self._sock], [], [], 0)
        except (OSError, ValueError):
            return -1
        if not ready:
            return 0
        try:
            # select said "readable" — recv returns control immediately
            data = self._sock.recv(65536, socket.MSG_PEEK)
        except (BlockingIOError, InterruptedError):
            return 0
        except ConnectionResetError:
            return 1  # reset — let read() handle it and disconnect
        except OSError:
            return -1
        # EOF (data == b"") also counts as "a reason to enter read()",
        # otherwise closing the socket would go unnoticed.
        return len(data) or 1
