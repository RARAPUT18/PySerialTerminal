"""Тесты плагинов (без реального оборудования)."""
import pytest
from plugins.serial_plugin import SerialInterface
from plugins.tcp_plugin import TcpInterface
from plugins.udp_plugin import UdpInterface
from plugins.ssh_plugin import SshInterface
from plugins.segger_rtt_plugin import SeggerRttInterface
from plugin_base import BasePortInterface


class TestSerial:
    def test_schema(self):
        s = SerialInterface()
        assert s.name == "Serial"
        assert "port" in s.parameters_schema
        assert s.parameters_schema["port"]["required"] is True

    def test_not_connected_by_default(self):
        s = SerialInterface()
        assert s.is_connected is False

    def test_disconnect_without_connect(self):
        s = SerialInterface()
        s.disconnect()  # not raise
        assert s.is_connected is False


class TestTcp:
    def test_schema(self):
        t = TcpInterface()
        assert t.name == "TCP"

    def test_connect_bad_host_timeout(self):
        t = TcpInterface()
        # 192.0.2.0 — TEST-NET, не маршрутизируется, быстро timeout
        with pytest.raises(Exception):
            t.connect({"host": "192.0.2.0", "port": 12345, "timeout": 0.1})
        assert t.is_connected is False


class TestUdp:
    def test_schema(self):
        u = UdpInterface()
        assert u.name == "UDP"

    def test_connect_local(self):
        u = UdpInterface()
        assert u.connect({"local_port": 0})  # OS picks port
        assert u.is_connected is True
        u.disconnect()
        assert u.is_connected is False

    def test_write_without_connect(self):
        u = UdpInterface()
        assert u.write(b"hi") == 0


class TestSsh:
    def test_schema(self):
        s = SshInterface()
        assert s.name == "SSH"

    def test_not_connected_by_default(self):
        s = SshInterface()
        assert s.is_connected is False


class TestSeggerRtt:
    def test_schema(self):
        r = SeggerRttInterface()
        assert r.name == "SEGGER RTT"

    def test_connect_reports_not_implemented(self):
        """Заглушка не должна притворяться рабочим транспортом."""
        r = SeggerRttInterface()
        with pytest.raises(NotImplementedError):
            r.connect({})
        assert r.is_connected is False


class TestPluginContract:
    """Все плагины должны быть подклассами BasePortInterface."""
    def test_serial_base(self):
        assert issubclass(SerialInterface, BasePortInterface)

    def test_tcp_base(self):
        assert issubclass(TcpInterface, BasePortInterface)

    def test_udp_base(self):
        assert issubclass(UdpInterface, BasePortInterface)

    def test_ssh_base(self):
        assert issubclass(SshInterface, BasePortInterface)

    def test_segger_base(self):
        assert issubclass(SeggerRttInterface, BasePortInterface)
