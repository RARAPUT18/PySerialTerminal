"""
Многокодировочный вывод: каждая вкладка — свой декодер.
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

    def __init__(self, name: str, codec_name: str, max_lines: int = 2000):
        super().__init__()
        self.name = name
        self.codec_name = codec_name
        self.max_lines = max_lines
        self.lines: List[str] = []
        # Убедимся, что кодек зарегистрирован (hex обрабатывается отдельно)
        if codec_name != "hex":
            codecs.lookup(codec_name)

    def feed(self, data: bytes, direction: str = "RX") -> None:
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
        for line in text.splitlines(keepends=True):
            self.lines.append(line)
        while len(self.lines) > self.max_lines:
            self.lines.pop(0)
        self.updated.emit("".join(self.lines))

    def get_text(self) -> str:
        return "".join(self.lines)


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
        for tab in self.tabs.values():
            tab.feed(data, direction)

    def default_tabs(self) -> None:
        """Стандартный набор вкладок."""
        for c in ("utf-8", "cp1251", "hex"):
            self.add_tab(c, c)
