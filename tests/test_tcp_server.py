"""Tests for TCP Server mode.

Disabled: a real loopback socket is required, and in some
environments (proxychains) it is unavailable. The test code
matches the actual `TcpServerThread` API (signals
`received`/`status`/`disconnected`, without kwargs
`on_receive`/`on_status`).
"""
import socket
import time

import pytest

pytest.importorskip("PyQt6")
pytestmark = pytest.mark.skip(reason="requires real loopback, blocked by proxychains")

from PyQt6.QtCore import QCoreApplication, QEventLoop, QTimer  # noqa: E402

from gui.main_window import TcpServerThread  # noqa: E402


def _pump(ms: int = 300) -> None:
    """Run Qt events so signals from the server thread are delivered."""
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


@pytest.fixture(scope="module")
def qapp():
    app = QCoreApplication.instance() or QCoreApplication([])
    yield app


def _start_server(port: int, received: list) -> TcpServerThread:
    server = TcpServerThread(port)
    server.signals.received.connect(received.append)
    server.signals.status.connect(lambda _msg: None)
    server.start()
    time.sleep(0.3)
    return server


def test_tcp_server_broadcast(qapp):
    """TCP server accepts a client and sends data to the hub."""
    received = []
    server = _start_server(13337, received)
    try:
        client = socket.create_connection(("127.0.0.1", 13337), timeout=2)
        client.sendall(b"hello tcp")
        _pump()
        assert received == [b"hello tcp"]
        client.close()
    finally:
        server.stop()


def test_tcp_server_send(qapp):
    """The server can send data to the connected client."""
    received = []
    server = _start_server(13338, received)
    try:
        client = socket.create_connection(("127.0.0.1", 13338), timeout=2)
        _pump(100)
        n = server.send(b"hello from server")
        assert n == len(b"hello from server")
        data = client.recv(4096)
        assert data == b"hello from server"
        client.close()
    finally:
        server.stop()


def test_tcp_server_has_client(qapp):
    """has_client() reflects whether a connection exists (used in _doSend)."""
    received = []
    server = _start_server(13339, received)
    try:
        assert server.has_client() is False
        client = socket.create_connection(("127.0.0.1", 13339), timeout=2)
        _pump(100)
        assert server.has_client() is True
        client.close()
    finally:
        server.stop()