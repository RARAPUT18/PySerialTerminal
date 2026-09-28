"""
Абстрактный интерфейс всех транспортных плагинов.
Каждый плагин — модуль в plugins/*.py, экспортирующий класс,
унаследованный от BasePortInterface.
"""
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any


class BasePortInterface(ABC):
    """Базовый класс транспортного плагина."""

    # Отображаемое имя (для UI)
    name: str = "base"
    # Короткое описание
    description: str = ""
    # Список параметров, которые нужны для подключения
    # Формат: {key: {"label": str, "type": str, "default": Any, "required": bool}}
    # type: "str" | "int" | "float" | "bool" | "combo"
    parameters_schema: Dict[str, Dict[str, Any]] = {}

    def __init__(self):
        self._connected = False

    @abstractmethod
    def connect(self, params: Dict[str, Any]) -> bool:
        """Установить соединение по заданным параметрам."""
        ...

    @abstractmethod
    def disconnect(self) -> None:
        """Закрыть соединение."""
        ...

    @abstractmethod
    def read(self, size: int = 4096) -> bytes:
        """Читать данные. Блокирующий или неблокирующий — на усмотрение плагина."""
        ...

    @abstractmethod
    def write(self, data: bytes) -> int:
        """Записать данные. Вернуть кол-во байт."""
        ...

    @abstractmethod
    def available(self) -> int:
        """Сколько байт доступно для чтения (или -1 если unknown)."""
        ...

    @property
    def is_connected(self) -> bool:
        return self._connected

    # ---- Опциональные хуки ----
    def on_stop(self) -> None:
        """Вызывается при закрытии приложения — для корректного отключения."""
        if self._connected:
            self.disconnect()

    def format_rx(self, data: bytes) -> str:
        """Хелпер: hex-дамп принятых данных (для логов)."""
        return " ".join(f"{b:02X}" for b in data)
