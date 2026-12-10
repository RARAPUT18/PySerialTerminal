"""
Многокодекодировочный вывод: каждая вкладка — свой декодер.
Подписывается на сигнал bytes_received, декодирует через codecs.register.
"""
import codecs
from datetime import datetime
from typing import Dict, List
from PyQt6.QtCore import QObject, pyqtSignal

from core.hex_lexer import bytes_to_hex


def _timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


class CodecTab(QObject):
    """One output tab: decodes incoming bytes into its own codec."""
    updated = pyqtSignal(str)  # decoded text
    line_received = pyqtSignal(str)  # одна новая строка (для GUI new_part)

    def __init__(self, name: str, codec_name: str, max_lines: int = 2000):
        super().__init__()
        self.name = name
        self.codec_name = codec_name
        self.max_lines = max_lines
        self.lines: List[str] = []
        self._pending = ""  # незавершённая последняя строка (без \n)
        # Убедимся, что кодек зарегистрирован (hex обрабатывается отдельно)
        if codec_name != "hex":
            codecs.lookup(codec_name)

    def feed(self, data: bytes, direction: str = "RX", ts: str | None = None) -> None:
        if ts is None:
            ts = _timestamp()
        dir_tag = f"[{direction}] "
        # Hex-режим: отображение байтов в шестнадцатеричном виде
        if self.codec_name == "hex":
            chunk = bytes_to_hex(data)
            text = f"[{ts}] {dir_tag}{chunk}\n"
        else:
            try:
                text = data.decode(self.codec_name, errors="replace")
            except (LookupError, TypeError):
                text = data.decode("utf-8", errors="replace")
            text = f"[{ts}] {dir_tag}{text}"
        # Нормализация \r\n → \n чтобы QPlainTextEdit корректно сравнивал
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        # Если есть незавершённая строка от прошлого вызова — присоединяем
        # и эмитим ТОЛЬКО объединённую строку (не дублируем)
        lines = text.splitlines(keepends=True)
        if self._pending and lines:
            # Добавляем \n если _pending не заканчивается на \n
            pending = self._pending
            if not pending.endswith("\n"):
                pending += "\n"
            lines[0] = pending + lines[0]
            self._pending = ""
        elif self._pending:
            # Нет новых строк — буферизируем как есть
            pass
        # Если последняя строка не заканчивается \n — буферизируем её,
        # но НЕ отдаём наружу: иначе неполная строка и попадёт в lines,
        # и задублируется в get_text() при следующем feed().
        if lines and not lines[-1].endswith("\n"):
            self._pending = lines[-1]
            lines = lines[:-1]
        else:
            self._pending = ""
        for line in lines:
            self.lines.append(line)
        while len(self.lines) > self.max_lines:
            self.lines.pop(0)
        self.updated.emit("".join(self.lines))
        # Эмитим каждую новую строку отдельно для всех вкладок (было: только utf-8)
        for line in lines:
            self.line_received.emit(line)

    def get_text(self) -> str:
        return "".join(self.lines) + self._pending

    def clear(self) -> None:
        """Полная очистка вкладки, включая незавершённый хвост строки."""
        self.lines.clear()
        self._pending = ""


class MultiCodecHub(QObject):
    """
    Хаб: управляет набором CodecTab, рассылает принятые байты
    на все вкладки (каждая декодирует по-своему).
    """
    tab_added = pyqtSignal(str)   # имя новой вкладки
    tab_removed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.tabs: Dict[str, CodecTab] = {}

    def add_tab(self, name: str, codec_name: str) -> CodecTab:
        tab = CodecTab(name, codec_name)
        self.tabs[name] = tab
        self.tab_added.emit(name)
        return tab

    def remove_tab(self, name: str) -> None:
        if name in self.tabs:
            del self.tabs[name]
            self.tab_removed.emit(name)

    def feed(self, data: bytes, direction: str = "RX") -> None:
        ts = _timestamp()
        for tab in self.tabs.values():
            tab.feed(data, direction, ts)

    def default_tabs(self) -> None:
        """Стандартный набор вкладок."""
        for c in ("utf-8", "cp1251", "hex"):
            self.add_tab(c, c)
