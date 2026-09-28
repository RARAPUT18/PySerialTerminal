"""Тесты config."""
import tempfile
from pathlib import Path
from config import AppConfig


def test_load_save():
    with tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False, encoding="utf-8") as f:
        f.write('last_interface = "Serial"\n\n[interface_params]\nport = "/dev/ttyUSB0"\nbaudrate = 115200\n\ncodecs = ["utf-8", "cp1251"]\n\n[window]\nwidth = 800\nheight = 600\n\ncrlf = true\neol_type = "CRLF"\n')
        path = Path(f.name)
    try:
        c = AppConfig(path)
        assert c.get("last_interface") == "Serial"
        assert c.get("interface_params", {}).get("port") == "/dev/ttyUSB0"
        assert c.data.get("crlf") is True
        assert c.data.get("eol_type") == "CRLF"
        c.set("crlf", False)
        assert c.get("crlf") is False
        c.set_interface("UDP", {"local_port": 9999})
        assert c.data["last_interface"] == "UDP"
        assert c.data["interface_params"]["local_port"] == 9999
        # reload
        c2 = AppConfig(path)
        assert c2.get("last_interface") == "UDP"
    finally:
        path.unlink()


def test_history():
    with tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False, encoding="utf-8") as f:
        f.write("last_interface = ''\n\n[interface_params]\n\ncodecs = ['utf-8']\n\n[window]\nwidth = 800\nheight = 600\n")
        path = Path(f.name)
    try:
        c = AppConfig(path)
        c.set_interface("TCP", {"host": "1.2.3.4", "port": 80})
        c.set_interface("TCP", {"host": "5.6.7.8", "port": 443})
        hist = c.get_history("TCP")
        assert len(hist) == 2
        assert hist[0]["host"] == "5.6.7.8"
        # Дубль не добавляется
        c.set_interface("TCP", {"host": "5.6.7.8", "port": 443})
        assert len(c.get_history("TCP")) == 2
    finally:
        path.unlink()


def test_discover():
    c = AppConfig(AppConfig.discover())
    assert isinstance(c.data, dict)
