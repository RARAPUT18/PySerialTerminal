"""
SSH Serial plugin — external serial on embedded Linux via SSH.
Connects via SSH to the target device and works with /dev/tty* directly.

Dependencies: paramiko (pip install paramiko)

Usage:
    plugin = SshSerialInterface()
    plugin.connect({
        "host": "192.168.1.1", "port": 22, "username": "root",
        "password": "", "key_path": "",
        "serial_port": "/dev/ttymxc2", "baudrate": "115200",
    })
    plugin.write(b"hello")
    data = plugin.read()

Sync settings with the SSH plugin:
    from plugins.ssh_plugin import SshInterface
    ssh = SshInterface()
    ssh_params = ssh.parameters_schema  # common SSH fields
    # Or export from config:
    # config.data["interface_params"] contains the latest SSH params
"""
import socket
import paramiko
import logging
from typing import Dict, Any
from plugin_base import BasePortInterface

logger = logging.getLogger(__name__)


class SshSerialInterface(BasePortInterface):
    name = "SSH Serial"
    description = "External serial on embedded Linux via SSH (stty wrapper)"

    parameters_schema = {
        # SSH connection (shared with SSH plugin)
        "host":     {"label": "Host", "type": "str", "default": "192.168.1.1", "required": True},
        "port":     {"label": "Port", "type": "int", "default": 22, "required": False},
        "username": {"label": "User", "type": "str", "default": "root", "required": True},
        "password": {"label": "Password", "type": "str", "default": "", "required": False},
        "key_path": {"label": "Key file", "type": "str", "default": "", "required": False},
        # Serial target
        "serial_port":  {"label": "Serial port", "type": "str", "default": "/dev/ttymxc2", "required": True},
        "baudrate":     {"label": "Baudrate", "type": "combo", "default": "115200",
                            "options": ["1200", "2400", "4800", "9600", "19200", "38400", "57600", "115200", "230400", "460800", "921600"], "required": False},
    }

    def __init__(self):
        super().__init__()
        self._client: paramiko.SSHClient | None = None
        self._read_chan: paramiko.Channel | None = None
        self._write_chan: paramiko.Channel | None = None
        self._serial_port = ""
        self._baudrate = ""
        # Common SSH fields (without serial_port/baudrate) for synchronization
        self._ssh_params: Dict[str, Any] = {}

    # ---- SSH helpers ----

    def _sync_ssh_params(self, params: Dict[str, Any]) -> None:
        """Remember the common SSH fields and update ssh_params.

        The method was called from connect() but did not exist — any
        SSH Serial startup crashed with AttributeError. The config is
        written only when it is passed from outside: the plugin must
        not create a second AppConfig instance and overwrite the file
        outside the GUI.
        """
        shared = {
            k: params[k]
            for k in ("host", "port", "username", "password", "key_path")
            if k in params
        }
        self._ssh_params = shared
        config = getattr(self, "config", None)
        if config is None:
            return
        try:
            ssh_params = config.get_interface_params("SSH")
            ssh_params.update(shared)
            config.data["ssh_params"] = ssh_params
        except Exception as e:  # noqa: BLE001
            logger.warning("ssh params sync failed: %s", e)

    def _make_ssh_client(self) -> paramiko.SSHClient:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.WarningPolicy())
        return client

    def _connect_ssh(self, params: Dict[str, Any]) -> paramiko.SSHClient:
        client = self._make_ssh_client()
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
        client.connect(**kw)
        return client

    # ---- Serial PTY exec ----

    def connect(self, params: Dict[str, Any]) -> bool:
        self.disconnect()
        host = params["host"]
        port = int(params.get("port", 22))
        username = params["username"]
        password = params.get("password", "")
        key_path = params.get("key_path", "")
        serial_port = params.get("serial_port", "/dev/ttymxc2")
        baudrate = params.get("baudrate", "115200")

        # Sync SSH settings to config for other plugins (SSH plugin)
        self._sync_ssh_params(params)

        # Connect SSH
        logger.info("connecting SSH to %s:%d user=%s", host, port, username)
        self._client = self._connect_ssh(params)
        logger.info("SSH connected to %s:%d", host, port)

        # Channel 1: for writing to serial port (exec, no PTY noise)
        logger.info("opening serial port %s @ %s bps", serial_port, baudrate)
        write_chan = self._client.get_transport().open_session()
        write_chan.settimeout(0.1)
        write_chan.exec_command(
            f"stty -F {serial_port} {baudrate} raw -echo min 0 time 5 2>/dev/null; "
            f"cat {serial_port}"
        )
        self._write_chan = write_chan

        # Channel 2: for reading from serial port (separate exec)
        read_chan = self._client.get_transport().open_session()
        read_chan.settimeout(0.1)
        read_chan.exec_command(f"cat {serial_port}")
        self._read_chan = read_chan

        self._connected = True
        logger.info("SSH Serial ready on %s @ %s bps", serial_port, baudrate)
        return True

    def disconnect(self) -> None:
        for ch in (getattr(self, "_read_chan", None), getattr(self, "_write_chan", None)):
            if ch:
                try:
                    ch.close()
                except Exception:
                    pass
        if self._client:
            try:
                self._client.close()
            except Exception:
                pass
        self._read_chan = None
        self._write_chan = None
        self._client = None
        self._connected = False

    def read(self, size: int = 4096) -> bytes:
        """Read available data from serial port via SSH read channel."""
        ch = getattr(self, "_read_chan", None)
        if not ch:
            return b""
        out = b""
        try:
            while ch.recv_ready():
                out += ch.recv(size)
        except (socket.error, EOFError, OSError):
            pass
        return out

    def write(self, data: bytes) -> int:
        """Send data to serial port via SSH write channel."""
        ch = getattr(self, "_write_chan", None)
        if not ch:
            return 0
        try:
            ch.sendall(data)
            return len(data)
        except (socket.error, EOFError, OSError):
            return 0

    def available(self) -> int:
        """Number of bytes that can be read from the read channel (estimate)."""
        ch = getattr(self, "_read_chan", None)
        if not ch:
            return 0
        try:
            qsize = getattr(getattr(ch, "in_buffer", None), "qsize", None)
            if callable(qsize):
                return int(qsize())
        except Exception:
            pass
        try:
            return 1 if ch.recv_ready() else 0
        except Exception:
            return 0

    @property
    def is_connected(self) -> bool:
        return self._connected and self._read_chan is not None
