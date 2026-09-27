"""Тесты TCP Server mode (отключены в CI — требуют локального socket)."""
import pytest

pytestmark = pytest.mark.skip(reason="requires real loopback, blocked by proxychains")

import socket
import threading
import time
from core.decoder import MultiCodecHub


def test_tcp_server_broadcast():
    """TCP сервер принимает клиента и шлёт данные в hub."""
    received = []

    def on_receive(data: bytes):
        received.append(data)

    from main import TcpServerThread
    server = TcpServerThread(
        13337,
        on_receive=on_receive,
        on_status=lambda msg: None,
    )
    server.start()
    time.sleep(0.3)

    # Клиент подключается и шлёт данные
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect(("localhost", 13337))
    client.sendall(b"hello tcp")
    time.sleep(0.3)

    assert len(received) == 1
    assert received[0] == b"hello tcp"

    client.close()
    server.stop()
    server.join(timeout=2)


def test_tcp_server_echo():
    """Сервер может отправить данные клиенту."""
    received = []

    def on_receive(data: bytes):
        received.append(data)

    from main import TcpServerThread
    server = TcpServerThread(
        13338,
        on_receive=on_receive,
        on_status=lambda msg: None,
    )
    server.start()
    time.sleep(0.3)

    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect(("localhost", 13338))
    # Сервер шлёт ответ
    n = server.send(b"hello from server")
    assert n == 16
    data = client.recv(4096)
    assert data == b"hello from server"

    client.close()
    server.stop()
    server.join(timeout=2)
