"""
Multi-codec output: each tab has its own decoder.
Subscribes to the bytes_received signal, decodes via codecs.register.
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
    line_received = pyqtSignal(str)  # one new line (for the GUI new_part)

    def __init__(self, name: str, codec_name: str, max_lines: int = 2000):
        super().__init__()
        self.name = name
        self.codec_name = codec_name
        self.max_lines = max_lines
        self.lines: List[str] = []
        self._pending = ""  # incomplete last line (without \n)
        # Ensure the codec is registered (hex is handled separately)
        if codec_name != "hex":
            codecs.lookup(codec_name)

    def feed(self, data: bytes, direction: str = "RX", ts: str | None = None) -> None:
        if ts is None:
            ts = _timestamp()
        dir_tag = f"[{direction}] "
        # Hex mode: display bytes in hexadecimal
        if self.codec_name == "hex":
            chunk = bytes_to_hex(data)
            text = f"[{ts}] {dir_tag}{chunk}\n"
        else:
            try:
                text = data.decode(self.codec_name, errors="replace")
            except (LookupError, TypeError):
                text = data.decode("utf-8", errors="replace")
            text = f"[{ts}] {dir_tag}{text}"
        # Normalize \r\n → \n so QPlainTextEdit compares correctly
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        # If there is an incomplete line from the previous call —
        # join it and emit only the combined line (do not duplicate)
        lines = text.splitlines(keepends=True)
        if self._pending and lines:
            # Add \n if _pending does not end with \n
            pending = self._pending
            if not pending.endswith("\n"):
                pending += "\n"
            lines[0] = pending + lines[0]
            self._pending = ""
        elif self._pending:
            # No new lines — buffer as is
            pass
        # If the last line does not end with \n — buffer it,
        # but do NOT emit it: otherwise an incomplete line would go
        # into lines, and it would be duplicated in get_text() on the
        # next feed().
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
        # Emit each new line separately for all tabs (was: only utf-8)
        for line in lines:
            self.line_received.emit(line)

    def get_text(self) -> str:
        return "".join(self.lines) + self._pending

    def clear(self) -> None:
        """Fully clear the tab, including an incomplete line tail."""
        self.lines.clear()
        self._pending = ""


class MultiCodecHub(QObject):
    """
    Hub: manages a set of CodecTab, routes received bytes
    to all tabs (each decodes on its own).
    """
    tab_added = pyqtSignal(str)   # name of the new tab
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
        """Standard set of tabs."""
        for c in ("utf-8", "cp1251", "hex"):
            self.add_tab(c, c)
