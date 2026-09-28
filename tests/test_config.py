"""Тесты config."""
import tempfile
from pathlib import Path
from config import AppConfig


def test_load_save():
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as f:
        f.write(
            "last_interface: Serial\n"
            "serial_params:\n"
            "  port: /dev/ttyUSB0\n"
            "  baudrate: 115200\n"
            "tcp_params: {}\n"
            "ssh_params: {}\n"
            "udp_params: {}\n"
            "codecs:\n"
            "  - utf-8\n"
            "  - cp1251\n"
            "  - hex\n"
            "window:\n"
            "  width: 800\n"
            "  height: 600\n"
            "crlf: true\n"
            "eol_type: CRLF\n"
        )
        path = Path(f.name)
    try:
        c = AppConfig(path)
        assert c.get("last_interface") == "Serial"
        assert c.get_interface_params("Serial").get("port") == "/dev/ttyUSB0"
        assert c.data.get("crlf") is True
        assert c.data.get("eol_type") == "CRLF"
        c.set("crlf", False)
        assert c.get("crlf") is False
        c.set_interface("UDP", {"local_port": 9999})
        assert c.data["last_interface"] == "UDP"
        assert c.data["udp_params"]["local_port"] == 9999
        # reload
        c2 = AppConfig(path)
        assert c2.get("last_interface") == "UDP"
        assert c2.get_interface_params("UDP").get("local_port") == 9999
    finally:
        path.unlink()


def test_discover():
    c = AppConfig(AppConfig.discover())
    assert isinstance(c.data, dict)
