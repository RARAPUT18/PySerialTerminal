"""
CLI-версия терминала на Textual (TUI).
Полностью совместим с Qt-интерфейсом: использует core/, plugins/, config.py.
Запуск: python -m cli.terminal  или  python cli/run.py
"""
import sys
from pathlib import Path

# Работаем из корня проекта
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

from textual import on
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import (
    Header, Footer, TabbedContent, TabPane, Static,
    ListView, Label, Input, Button, Log, Select,
)
from textual.events import Key

import logging
from config import AppConfig
from plugin_base import BasePortInterface
from plugin_loader import PluginLoader
from core.decoder_data import MultiCodecHubData
from core.hex_lexer import bytes_to_hex

logger = logging.getLogger(__name__)


class CliTerminal(App):
    """Textual TUI — полный аналог Qt-интерфейса."""

    CSS = """
    Screen {
        layout: vertical;
    }
    #conn_group {
        height: auto;
        padding: 1;
        background: $surface;
        border: solid $primary;
    }
    #input_row {
        height: auto;
        padding: 1;
        background: $surface;
    }
    #input_field {
        width: 1fr;
        margin-right: 1;
    }
    #status_bar {
        height: 1;
        background: $primary;
        color: $text;
        padding: 0 1;
    }
    Button {
        margin: 0 1;
    }
    """

    def __init__(self, config: AppConfig):
        super().__init__()
        self.config = config
        self.hub = MultiCodecHubData()
        self._plugin: BasePortInterface | None = None
        self._tx_history: list[bytes] = []
        self._tx_history_idx = -1
        self._poll_timer = None
        self.plugins = PluginLoader.discover()
        self._iface_params: dict = {}
        self._rx_text: dict[str, str] = {}

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="conn_group"):
            with Horizontal():
                self.cb_iface = Select(
                    [(name, name) for name in sorted(self.plugins.keys())],
                    prompt="Interface",
                    id="cb_iface",
                )
                yield self.cb_iface
                self.btn_connect = Button("Connect", variant="primary", id="connect")
                yield self.btn_connect
                self.btn_disconnect = Button("Disconnect", id="disconnect", disabled=True)
                yield self.btn_disconnect
            self.lbl_status = Static("Not connected", id="lbl_status")
            yield self.lbl_status
        self.tx_tabs_widget = TabbedContent(id="tx_tabs")
        yield self.tx_tabs_widget
        self.btn_clear_tx = Button("Clear TX", variant="error", id="clear_tx")
        yield self.btn_clear_tx
        self.rx_tabs_widget = TabbedContent(id="rx_tabs")
        yield self.rx_tabs_widget
        self.btn_clear_rx = Button("Clear RX", variant="error", id="clear_rx")
        yield self.btn_clear_rx
        with Horizontal(id="input_row"):
            self.input_codec = Input(placeholder="Encode: utf-8", id="input_codec")
            self.input_codec.value = "utf-8"
            self.input_field = Input(placeholder="Введите текст или hex (01 02 FF)...", id="input_field")
            self.btn_send = Button("Send", variant="primary", id="send")
            yield self.input_codec
            yield self.input_field
            yield self.btn_send
        with Horizontal(id="status_bar"):
            self.status_label = Static("Ready", id="status_label")
            yield self.status_label
        yield Footer()

    def on_mount(self) -> None:
        """Инициализация вкладок при старте."""
        codec_names = self.config.data.get("codecs", ["utf-8", "cp1251", "hex"])
        for codec in codec_names:
            list_view = ListView(id=f"tx_list_{codec}")
            self.tx_tabs_widget.add_pane(TabPane(codec, list_view))
            rx_log = Log(id=f"rx_log_{codec}")
            self.rx_tabs_widget.add_pane(TabPane(codec, rx_log))
        # Load TX history from log file
        self._load_tx_log()
        self.input_field.focus()
        self._set_status("Ready")
        self._poll_timer = self.set_interval(0.15, self._poll)

    def _poll(self) -> None:
        """Poll serial/port for incoming data."""
        if not self._plugin:
            return
        if not self._plugin.is_connected:
            # Порт закрылся (устройство отключили) — сбрасываем состояние,
            # но не падаем: is_connected в базовом классе — property.
            self._plugin = None
            self.btn_connect.disabled = False
            self.btn_disconnect.disabled = True
            self._set_status("Disconnected")
            return
        try:
            n = self._plugin.available()
            if n and n > 0:
                data = self._plugin.read(n)
                if data:
                    self.hub.feed(data, direction="RX")
        except Exception as e:
            self._set_status(f"Read error: {e}")

    def on_unmount(self) -> None:
        if self._poll_timer:
            self._poll_timer.stop()
        if self._plugin:
            self._plugin.on_stop()

    # ---- TX history helpers ----

    def _load_tx_log(self) -> None:
        """Load TX history from log file on startup."""
        tx_log = _PROJECT_ROOT / "config" / "tx_log.txt"
        if not tx_log.exists():
            return
        try:
            text = tx_log.read_text(encoding="utf-8")
        except Exception:
            return
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("[") and "]" in line:
                _, _, hexpart = line.partition("]")
                hexpart = hexpart.strip()
                try:
                    data = bytes.fromhex(hexpart)
                    self._tx_history.append(data)
                except (ValueError, TypeError):
                    pass
        self._tx_history_idx = -1

    def _add_tx_to_history(self, data: bytes) -> None:
        self._tx_history.append(data)
        self._tx_history_idx = len(self._tx_history)
        if len(self._tx_history) > 200:
            self._tx_history.pop(0)
            self._tx_history_idx = len(self._tx_history)

    def _set_status(self, text: str) -> None:
        self.status_label.update(text)
        self.lbl_status.update(text)

    def _on_rx_update(self, codec: str, text: str) -> None:
        """Update RX log for a codec tab with auto-scroll."""
        log = self.query_one(f"#rx_log_{codec}", Log)
        prev = self._rx_text.get(codec, "")
        normalized = text.replace("\r\n", "\n")
        if normalized.startswith(prev) and len(normalized) > len(prev):
            # New content appended
            new_part = normalized[len(prev):]
            if new_part:
                log.write(new_part, scroll_end=True)
        elif normalized != prev:
            # Full refresh
            log.clear()
            log.write(normalized, scroll_end=True)
        self._rx_text[codec] = normalized

    # ---- Send ----

    def _do_send(self, data: bytes, raw_text: str) -> None:
        eol = b"\r\n" if self.config.data.get("crlf", True) else b"\n"
        data_with_eol = data + eol
        if self._plugin and self._plugin.is_connected:
            try:
                self._plugin.write(data_with_eol)
            except Exception as e:
                self._set_status(f"Send error: {e}")
                return
            self._add_tx_to_history(data)
            self._tx_history_idx = -1
            self._set_status(f"Sent {len(data_with_eol)} bytes")
        else:
            self._set_status("Not connected — nothing sent")

    @on(Input.Submitted, "#input_field")
    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        if not text:
            return
        codec = self.input_codec.value.strip() or "utf-8"
        try:
            if codec == "hex":
                data = bytes.fromhex(text.replace(" ", ""))
            else:
                data = text.encode(codec)
        except (ValueError, LookupError) as e:
            self._set_status(f"Encode error: {e}")
            return
        self._do_send(data, text)
        self.input_field.value = ""
        self.input_field.focus()

    @on(Button.Pressed, "#send")
    def on_send_pressed(self, event: Button.Pressed) -> None:
        text = self.input_field.value.strip()
        if not text:
            return
        codec = self.input_codec.value.strip() or "utf-8"
        try:
            if codec == "hex":
                data = bytes.fromhex(text.replace(" ", ""))
            else:
                data = text.encode(codec)
        except (ValueError, LookupError) as e:
            self._set_status(f"Encode error: {e}")
            return
        self._do_send(data, text)
        self.input_field.value = ""
        self.input_field.focus()

    @on(Button.Pressed, "#connect")
    def on_connect(self, event: Button.Pressed) -> None:
        """Connect to selected interface using saved params."""
        iface_name = self.cb_iface.value
        if not iface_name:
            self._set_status("Select interface first")
            return
        params = self.config.get_interface_params(iface_name)
        # Fill missing params from plugin schema defaults
        plugin_cls = self.plugins.get(iface_name)
        if plugin_cls:
            schema = plugin_cls.parameters_schema or {}
            for key, meta in schema.items():
                if key not in params:
                    params[key] = meta.get("default", "")
        if not plugin_cls:
            self._set_status(f"Unknown interface: {iface_name}")
            return
        logger.info("connecting to %s with params: %s", iface_name, params)
        plugin = plugin_cls()
        ok = plugin.connect(params)
        if ok:
            self._plugin = plugin
            self._set_status(f"Connected: {iface_name}")
            self.btn_connect.disabled = True
            self.btn_disconnect.disabled = False
        else:
            self._set_status(f"Connect failed: {iface_name}")

    @on(Button.Pressed, "#disconnect")
    def on_disconnect(self, event: Button.Pressed) -> None:
        if self._plugin:
            self._plugin.on_stop()
            self._plugin = None
        self.btn_connect.disabled = False
        self.btn_disconnect.disabled = True
        self._set_status("Disconnected")

    @on(Button.Pressed, "#clear_tx")
    def on_clear_tx(self, event: Button.Pressed) -> None:
        self._tx_history.clear()
        self._tx_history_idx = -1
        for codec in self.hub.tabs:
            lv = self.query_one(f"#tx_list_{codec}", ListView)
            lv.clear()
        self._set_status("TX history cleared")

    @on(Button.Pressed, "#clear_rx")
    def on_clear_rx(self, event: Button.Pressed) -> None:
        for codec in self.hub.tabs:
            log = self.query_one(f"#rx_log_{codec}", Log)
            log.clear()
        self._set_status("RX cleared")

    # ---- Keyboard navigation ----

    def on_key(self, event: Key) -> None:
        """Arrow Up/Down — TX history navigation (newest first)."""
        if event.key == "up":
            if not self._tx_history:
                return
            self._tx_history_idx = min(self._tx_history_idx + 1, len(self._tx_history) - 1)
            data = self._tx_history[-(self._tx_history_idx + 1)]
            codec = self.input_codec.value.strip() or "utf-8"
            display = self._decode_for_display(data, codec)
            self.input_field.value = display
            event.stop()
        elif event.key == "down":
            if self._tx_history_idx <= 0:
                return
            self._tx_history_idx -= 1
            data = self._tx_history[-(self._tx_history_idx + 1)]
            codec = self.input_codec.value.strip() or "utf-8"
            display = self._decode_for_display(data, codec)
            self.input_field.value = display
            event.stop()

    def _decode_for_display(self, data: bytes, codec: str) -> str:
        try:
            if codec == "hex":
                return bytes_to_hex(data)
            return data.decode(codec, errors="replace")
        except (LookupError, TypeError):
            return repr(data)

    # ---- Plugin connection (called externally) ----

    def set_plugin(self, plugin: BasePortInterface) -> None:
        self._plugin = plugin
        self._set_status(f"Connected: {plugin.name}")
        self.btn_connect.disabled = True
        self.btn_disconnect.disabled = False

    def disconnect_plugin(self) -> None:
        if self._plugin:
            self._plugin.on_stop()
            self._plugin = None
        self.btn_connect.disabled = False
        self.btn_disconnect.disabled = True
        self._set_status("Disconnected")
