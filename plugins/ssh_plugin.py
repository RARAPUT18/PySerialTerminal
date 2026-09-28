"""
SSH plugin (exec shell on remote host).
Зависимость: paramiko (pip install paramiko)
"""
import socket
import paramiko
import logging
from typing import Dict, Any
from plugin_base import BasePortInterface

logger = logging.getLogger(__name__)


class SshInterface(BasePortInterface):
    name = "SSH"
    description = "SSH shell-сессия (paramiko)"

    parameters_schema = {
        "host":     {"label": "Host", "type": "str", "default": "192.168.1.1", "required": True},
        "port":     {"label": "Port", "type": "int", "default": 22, "required": False},
        "username": {"label": "User", "type": "str", "default": "root", "required": True},
        "password": {"label": "Password", "type": "str", "default": "", "required": False},
        "key_path": {"label": "Key file", "type": "str", "default": "", "required": False},
    }

    def __init__(self):
        super().__init__()
        self._client: paramiko.SSHClient | None = None
        self._chan: paramiko.Channel | None = None

    def connect(self, params: Dict[str, Any]) -> bool:
        self.disconnect()
        host = params["host"]
        port = int(params.get("port", 22))
        username = params["username"]
        logger.info("SSH connecting to %s:%d user=%s", host, port, username)
        self._client = paramiko.SSHClient()
        self._client.set_missing_host_key_policy(paramiko.WarningPolicy())
        kw = {
            "hostname": params["host"],
            "port": int(params.get("port", 22)),
            "username": params["username"],
            "timeout": 10,
            "allow_agent": False,
            "look_for_keys": False,
        }
        if params.get("password"):
            kw["password"] = params["password"]
        if params.get("key_path"):
            kw["key_filename"] = params["key_path"]
        self._client.connect(**kw)
        self._chan = self._client.invoke_shell(term="xterm")
        self._chan.settimeout(0.1)
        self._connected = True
        logger.info("SSH connected to %s:%d", host, port)
        return True

    def disconnect(self) -> None:
        if self._chan:
            try:
                self._chan.close()
            except Exception:
                pass
        if self._client:
            self._client.close()
        self._chan = None
        self._client = None
        self._connected = False

    def read(self, size: int = 4096) -> bytes:
        if not self._chan:
            return b""
        try:
            if self._chan.recv_ready():
                return self._chan.recv(size)
        except (socket.error, EOFError, OSError):
            pass
        return b""

    def write(self, data: bytes) -> int:
        if not self._chan:
            return 0
        self._chan.sendall(data)
        return len(data)

    def available(self) -> int:
        if not self._chan:
            return 0
        try:
            return self._chan.recv_ready()
        except Exception:
            return 0
