"""Тесты TCP Server mode.

Отключены: нужен реальный loopback-сокет, а в некоторых окружениях
(proxychains) он недоступен. Код тестов приведён в соответствие с
фактическим API `TcpServerThread` (сигналы `received`/`status`/
`disconnected`, без kwargs `on_receive`/`on_status`).
"""
import socket
import time

import pytest

pytest.importorskip("PyQt6")
pytestmark = pytest.mark.skip(reason="requires real loopback, blocked by proxychains")

from PyQt6.QtCore import QCoreApplication, QEventLoop, QTimer  # noqa: E402

from gui.main_window import TcpServerThread  # noqa: E402


def _pump(ms: int = 300) -> None:
    """Прокрутить события Qt, чтобы доставить сигналы из потока сервера."""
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
    """TCP сервер принимает клиента и шлёт данные в hub."""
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
    """Сервер может отправить данные подключённому клиенту."""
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
    """has_client() отражает наличие подключения (используется в _doSend)."""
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