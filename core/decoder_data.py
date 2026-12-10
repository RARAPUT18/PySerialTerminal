"""
Чистая (без Qt) логика декодирования для CLI/Textual.
CodecTabData + MultiCodecHubData — аналоги CodecTab/MultiCodecHub без сигналов.
"""
import threading
from datetime import datetime
from typing import Callable, Dict, List

from core.hex_lexer import bytes_to_hex


def _timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


class CodecTabData:
    """One output tab: decodes incoming bytes into its own codec (Qt-free)."""

    def __init__(self, name: str, codec_name: str, max_lines: int = 2000):
        self.name = name
        self.codec_name = codec_name
        self.max_lines = max_lines
        self.lines: List[str] = []
        self._listeners: List[Callable[[str], None]] = []
        self._line_listeners: List[Callable[[str], None]] = []
        self._pending = ""
        self._lock = threading.Lock()
        if codec_name != "hex":
            import codecs
            codecs.lookup(codec_name)

    def feed(self, data: bytes, direction: str = "RX", ts: str | None = None) -> None:
        if ts is None:
            ts = _timestamp()
        dir_tag = f"[{direction}] "
        if self.codec_name == "hex":
            chunk = bytes_to_hex(data)
            text = f"[{ts}] {dir_tag}{chunk}\n"
        else:
            try:
                text = data.decode(self.codec_name, errors="replace")
            except (LookupError, TypeError):
                text = data.decode("utf-8", errors="replace")
            text = f"[{ts}] {dir_tag}{text}"
        # Нормализация \r\n → \n для консистентности
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        # Если есть незавершённая строка от прошлого вызова — присоединяем
        # и эмитим ТОЛЬКО объединённую строку (не дублируем)
        lines = text.splitlines(keepends=True)
        if self._pending and lines:
            pending = self._pending
            if not pending.endswith("\n"):
                pending += "\n"
            lines[0] = pending + lines[0]
            self._pending = ""
            self._pending_ts = None
        elif self._pending:
            pass
        # Если последняя строка не заканчивается \n — буферизируем
        if lines and not lines[-1].endswith("\n"):
            self._pending = lines[-1]
            self._pending_ts = ts
            lines = lines[:-1]
        else:
            self._pending = ""
            self._pending_ts = None
        with self._lock:
            for line in lines:
                self.lines.append(line)
            while len(self.lines) > self.max_lines:
                self.lines.pop(0)
            snapshot = list(self.lines)
        self._emit()
        for cb in self._line_listeners:
            for line in lines:
                cb(line)

    def get_text(self) -> str:
        with self._lock:
            return "".join(self.lines) + getattr(self, '_pending', "")

    def clear(self) -> None:
        with self._lock:
            self.lines.clear()
            # Хвост незавершённой строки тоже сбрасываем, иначе после
            # "Clear RX" первый же feed() допишет к нему остаток.
            self._pending = ""
        self._emit()

    def on_update(self, cb: Callable[[str], None]) -> None:
        self._listeners.append(cb)

    def on_line(self, cb: Callable[[str], None]) -> None:
        self._line_listeners.append(cb)

    def _emit(self) -> None:
        text = self.get_text()
        for cb in self._listeners:
            cb(text)


class MultiCodecHubData:
    """Qt-free hub: manages CodecTabData objects, routes bytes to all tabs."""

    def __init__(self):
        self.tabs: Dict[str, CodecTabData] = {}

    def add_tab(self, name: str, codec_name: str) -> CodecTabData:
        tab = CodecTabData(name, codec_name)
        self.tabs[name] = tab
        return tab

    def remove_tab(self, name: str) -> None:
        if name in self.tabs:
            del self.tabs[name]

    def feed(self, data: bytes, direction: str = "RX") -> None:
        ts = _timestamp()
        for tab in self.tabs.values():
            tab.feed(data, direction, ts)

    def clear_tabs(self) -> None:
        for tab in self.tabs.values():
            tab.clear()

    def default_tabs(self) -> None:
        for c in ("utf-8", "cp1251", "hex"):
            self.add_tab(c, c)
