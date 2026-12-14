"""Python Universal Terminal — graphical interface.
Contains the MainWindow class with UI description and logic.
"""
import socket
import sys
import threading
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# For importing modules from plugins (parent directory)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QComboBox, QPushButton, QGroupBox, QLabel, QLineEdit,
    QPlainTextEdit, QSplitter, QTabWidget, QMenuBar, QStatusBar,
    QSpinBox, QDoubleSpinBox, QFormLayout, QMessageBox, QCheckBox,
    QListWidget, QListWidgetItem, QMenu, QSystemTrayIcon,
)
from PyQt6.QtGui import QAction, QTextCursor
from PyQt6.QtCore import Qt, QTimer, QThread, QObject, pyqtSignal

from app_info import APP_DISPLAY_NAME, APP_ID
from config import AppConfig
from plugin_base import BasePortInterface
from plugin_loader import PluginLoader
from core.decoder import MultiCodecHub, CodecTab
from core.hex_lexer import hex_to_bytes, bytes_to_hex
from gui.tray_icon import is_tray_available, load_app_icon, load_tray_icon


class TcpServerSignals(QObject):
    received = pyqtSignal(bytes)
    status = pyqtSignal(str)
    disconnected = pyqtSignal()


class TcpServerThread(QThread):
    """TCP server in a separate Qt thread — signals are safe for the GUI."""

    def __init__(self, port: int, parent=None):
        super().__init__(parent)
        self.port = port
        self.signals = TcpServerSignals()
        self._stop = threading.Event()
        self._server: socket.socket | None = None
        self._client: socket.socket | None = None

    def run(self):
        try:
            server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind(("0.0.0.0", self.port))
            server.listen(1)
            server.settimeout(0.5)
        except OSError as e:
            # Port is busy/unavailable: previously the thread failed
            # silently and the "Stop Server" button appeared without
            # a running server.
            logger.error("TCP server bind failed on port %s: %s", self.port, e)
            self.signals.status.emit(f"TCP Server error on port {self.port}: {e}")
            return
        self._server = server
        self.signals.status.emit(f"TCP Server listening on port {self.port}")
        while not self._stop.is_set():
            try:
                conn, addr = self._server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            self._client = conn
            self.signals.status.emit(f"TCP Client connected: {addr}")
            conn.settimeout(0.5)
            while not self._stop.is_set():
                try:
                    data = conn.recv(4096)
                except socket.timeout:
                    continue
                except OSError:
                    data = b""
                if not data:
                    break
                logger.info("TCP server recv: %d bytes: %s", len(data), repr(data))
                self.signals.received.emit(data)
            try:
                conn.close()
            except OSError:
                pass
            self._client = None
            self.signals.disconnected.emit()
        try:
            if self._server:
                self._server.close()
        except OSError:
            pass

    def has_client(self) -> bool:
        return self._client is not None

    def send(self, data: bytes) -> int:
        if not self._client:
            return 0
        try:
            self._client.sendall(data)
            return len(data)
        except OSError:
            return 0

    def stop(self):
        self._stop.set()
        if self._server:
            try:
                self._server.close()
            except OSError:
                pass
        if self._client:
            try:
                self._client.close()
            except OSError:
                pass
        self.quit()
        # Without waiting, QThread could finish after QWidget
        # destruction ( Qt: "QThread: Destroyed while thread is still running").
        self.wait(1000)


class _ConnectThread(QThread):
    """Background thread for connecting — does not block the GUI."""

    finished = pyqtSignal(object, bool, str)  # plugin, ok, error

    def __init__(self, cls, params: dict):
        super().__init__()
        self._cls = cls
        self._params = params
        self._error = ""

    def run(self):
        plugin = None
        try:
            plugin = self._cls()
            ok = plugin.connect(self._params)
            self.finished.emit(plugin, ok, "")
        except Exception as e:
            # Hand over the partially created plugin: the GUI will
            # close its resources (previously it was lost with
            # the exception).
            self._error = str(e)
            self.finished.emit(plugin, False, str(e))


class MainWindow(QMainWindow):
    def __init__(self, config: AppConfig):
        super().__init__()
        self.config = config
        self.setWindowTitle(APP_DISPLAY_NAME)
        self.resize(
            config.data.get("window", {}).get("width", 1400),
            config.data.get("window", {}).get("height", 800),
        )

        self.plugins = PluginLoader.discover()
        self.current_plugin: BasePortInterface | None = None
        self.hub = MultiCodecHub()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._pollRead)

        # Background connection: keep a reference so the thread is
        # not garbage-collected before it finishes, and do not
        # start it twice.
        self._connectThread: _ConnectThread | None = None
        self._connecting = False
        # While True, parameter autosave does not write
        # intermediate values (programmatic rebuild/apply of widgets).
        self._paramSaveLock = False


        # TCP Server mode
        self._tcpServer: TcpServerThread | None = None
        self._tcpServerMode = config.data.get("tcp_server_mode", False)
        self._tcpServerPort = config.data.get("tcp_server_port", 12345)

        # Serial port dropdown
        self._portCombo: QComboBox | None = None
        self._txHistoryIdx = -1
        self._tx_history: list[bytes] = []
        self._txLogPath = Path(__file__).resolve().parent.parent / "config" / "tx_log.txt"

        # Tray icon (created in _setupTrayIcon after UI)
        self._tray: QSystemTrayIcon | None = None
        self._trayMenu: QMenu | None = None

        self._buildUi()
        self._loadLastInterface()
        self._setupTrayIcon()

    # ---- UI ----
    def _buildUi(self):
        central = QWidget()
        self.setCentralWidget(central)
        rootLayout = QHBoxLayout(central)
        rootLayout.setContentsMargins(6, 6, 6, 6)
        rootLayout.setSpacing(6)

        # ===== LEFT PANEL: Settings (Connection block) =====
        leftPanel = QVBoxLayout()
        leftPanel.setSpacing(6)

        # --- Connection group ---
        conn = QGroupBox("Connection")
        connLayout = QVBoxLayout(conn)

        connLayout.addWidget(QLabel("Interface:"))
        self.cbInterface = QComboBox()
        self.cbInterface.addItems(sorted(self.plugins.keys()))
        self.cbInterface.currentIndexChanged.connect(self._onInterfaceChanged)
        connLayout.addWidget(self.cbInterface)

        # Scan button (visible only for Serial)
        self.btnScan = QPushButton("Scan Ports")
        self.btnScan.clicked.connect(self._scanPorts)
        self.btnScan.setVisible(False)
        connLayout.addWidget(self.btnScan)

        self.paramsFrame = QWidget()
        self.paramsLayout = QFormLayout(self.paramsFrame)
        self.paramsLayout.setContentsMargins(0, 0, 0, 0)
        self.paramsFrame.setFixedWidth(350)
        connLayout.addWidget(self.paramsFrame, 1)
        self.btnConnect = QPushButton("Connect")
        self.btnConnect.clicked.connect(self._onConnect)
        connLayout.addWidget(self.btnConnect)

        leftPanel.addWidget(conn)

        # --- EOL / CRLF settings ---
        eolGrp = QGroupBox("EOL")
        eolLayout = QVBoxLayout(eolGrp)
        self.chkCrlf = QCheckBox("Append EOL")
        self.chkCrlf.setChecked(self.config.data.get("crlf", True))
        self.chkCrlf.toggled.connect(self._saveEolSettings)
        eolLayout.addWidget(self.chkCrlf)
        eolRow = QHBoxLayout()
        eolRow.addWidget(QLabel("EOL:"))
        self.cbEol = QComboBox()
        self.cbEol.addItems(["CRLF", "LF", "CR"])
        self.cbEol.setCurrentText(self.config.data.get("eol_type", "CRLF"))
        self.cbEol.currentTextChanged.connect(self._saveEolSettings)
        eolRow.addWidget(self.cbEol)
        eolLayout.addLayout(eolRow)
        leftPanel.addWidget(eolGrp)

        leftPanel.addStretch()
        rootLayout.addLayout(leftPanel, 1)

        # ===== RIGHT PANEL: TX codec tabs + Input + RX codec tabs =====
        rightPanel = QVBoxLayout()
        rightPanel.setSpacing(6)

        # --- TX codec tabs (top) ---
        txGroup = QGroupBox("TX")
        txLayout = QVBoxLayout(txGroup)
        self.txTabs = QTabWidget()
        self.txTabWidgets = {}
        for codec in ["utf-8", "cp1251", "hex"]:
            listWidget = QListWidget()
            listWidget.itemClicked.connect(self._onTxItemClicked)
            self.txTabs.addTab(listWidget, codec)
            self.txTabWidgets[codec] = listWidget
        # Choosing a tab = selecting the send encoding (clicking the
        # history no longer conflicts with "Encode").
        self.txTabs.currentChanged.connect(self._onTxTabChanged)
        txLayout.addWidget(self.txTabs)
        self.btnClearTx = QPushButton("Clear TX")
        self.btnClearTx.clicked.connect(self._clearTxHistory)
        txLayout.addWidget(self.btnClearTx)
        rightPanel.addWidget(txGroup, 1)

        # Restore TX log from file
        self._loadTxLog()

        # --- Input group (middle) ---
        inputGrp = QGroupBox("Input")
        inputLayout = QVBoxLayout(inputGrp)
        self.hexInput = QLineEdit()
        self.hexInput.setPlaceholderText("Enter text or hex (01 02 FF)...")
        self.hexInput.returnPressed.connect(self._send)
        self.hexInput.setMaxLength(4096)
        self.hexInput.installEventFilter(self)
        inputLayout.addWidget(self.hexInput)

        # --- Send controls ---
        btnRow = QHBoxLayout()
        self.cbSendCodec = QComboBox()
        self.cbSendCodec.addItems(["utf-8", "cp1251", "hex"])
        self.cbSendCodec.setCurrentText("utf-8")
        btnRow.addWidget(QLabel("Encode:"))
        btnRow.addWidget(self.cbSendCodec)
        self.btnSend = QPushButton("Send")
        self.btnSend.clicked.connect(self._send)
        btnRow.addWidget(self.btnSend)
        btnRow.addStretch()
        inputLayout.addLayout(btnRow)

        rightPanel.addWidget(inputGrp)

        # --- RX codec tabs (bottom) ---
        rxGroup = QGroupBox("RX")
        rxLayout = QVBoxLayout(rxGroup)
        self.tabOutputs = QTabWidget()
        rxLayout.addWidget(self.tabOutputs)
        rxBtnRow = QHBoxLayout()
        self.btnClearRx = QPushButton("Clear RX")
        self.btnClearRx.clicked.connect(self._clearRxTabs)
        rxBtnRow.addWidget(self.btnClearRx)
        self.btnCopyRx = QPushButton("Copy RX")
        self.btnCopyRx.setToolTip("Copy contents of all RX tabs to clipboard")
        self.btnCopyRx.clicked.connect(self._copyRxTabs)
        rxBtnRow.addWidget(self.btnCopyRx)
        rxBtnRow.addStretch()
        rxLayout.addLayout(rxBtnRow)
        rightPanel.addWidget(rxGroup, 1)

        rootLayout.addLayout(rightPanel, 3)

        # --- Menu ---
        menubar = self.menuBar()
        fileMenu = menubar.addMenu("File")
        exitAct = QAction("Exit", self)
        exitAct.triggered.connect(self.close)
        fileMenu.addAction(exitAct)

        # --- Status ---
        self.statusBar().showMessage("Ready")

        # --- Poll timer ---
        self._timer.start(50)

        # Create the RX tabs immediately
        self._addRxTabs()

    def _saveEolSettings(self):
        self.config.data["crlf"] = self.chkCrlf.isChecked()
        self.config.data["eol_type"] = self.cbEol.currentText()
        chk = getattr(self, "chkTcpServer", None)
        if isinstance(chk, QCheckBox):
            self.config.data["tcp_server_mode"] = chk.isChecked()
        spin = getattr(self, "spinServerPort", None)
        if isinstance(spin, QSpinBox):
            self.config.data["tcp_server_port"] = spin.value()
        self.config.save()

    def _eolBytes(self) -> bytes:
        t = self.config.data.get("eol_type", "CRLF")
        if t == "LF":
            return b"\n"
        if t == "CR":
            return b"\r"
        return b"\r\n"

    def _addRxTabs(self):
        """Create RX codec tabs (called once at startup)."""
        for name in self.config.get("codecs", ["utf-8", "cp1251", "hex"]):
            try:
                tab = self.hub.add_tab(name, name)
            except Exception as e:
                # An unknown/corrupt codec in config.yaml must not
                # crash GUI startup
                logger.warning("skip RX tab %r: %s", name, e)
                continue
            editor = QPlainTextEdit()
            editor.setReadOnly(True)
            editor.setMaximumBlockCount(2000)
            self.tabOutputs.addTab(editor, name)
            tab.line_received.connect(lambda line, n=name, w=editor: self._onRxLine(n, w, line))

    def _onRxUpdate(self, editor: QPlainTextEdit, text: str) -> None:
        """Append new lines and auto-scroll to bottom."""
        if not text:
            return
        # Normalize \r\n → \n for correct comparison with QPlainTextEdit
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        current = editor.toPlainText()
        if normalized.startswith(current):
            new_part = normalized[len(current):]
        else:
            new_part = normalized
        if new_part:
            logger.info("GUI _onRxUpdate new_part=%r", repr(new_part))
            cursor = editor.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.MoveAnchor)
            editor.insertPlainText(new_part)
            cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.MoveAnchor)
            editor.setTextCursor(cursor)

    def _onRxLine(self, codec: str, editor: QPlainTextEdit, line: str) -> None:
        """Append a single new line."""
        if not line:
            return
        current = editor.toPlainText()
        if current.endswith(line):
            return
        cursor = editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.MoveAnchor)
        editor.insertPlainText(line)
        cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.MoveAnchor)
        editor.setTextCursor(cursor)

    def _currentTxCodec(self) -> str:
        """Codec of the active TX tab."""
        idx = self.txTabs.currentIndex()
        if idx < 0:
            return "utf-8"
        return self.txTabs.tabText(idx) or "utf-8"

    def _onTxTabChanged(self, idx: int) -> None:
        codec = self.txTabs.tabText(idx) if idx >= 0 else ""
        if codec:
            self.cbSendCodec.setCurrentText(codec)
        self._txHistoryIdx = -1

    def _onTxItemClicked(self, item: QListWidgetItem):
        """Clicking a TX message fills the input field in the
        selected codec."""
        data = item.data(Qt.ItemDataRole.UserRole)
        if data is None:
            return
        codec = self._currentTxCodec()
        try:
            if codec == "hex":
                display = bytes_to_hex(data)
            else:
                display = data.decode(codec, errors="replace")
        except (LookupError, TypeError):
            display = repr(data)
        self.hexInput.setText(display)

    def _decodeForInput(self, data: bytes) -> str:
        """Byte representation in the input field for the
        active tab's codec."""
        codec = self._currentTxCodec()
        try:
            if codec == "hex":
                return bytes_to_hex(data)
            return data.decode(codec, errors="replace")
        except (LookupError, TypeError):
            return repr(data)

    def eventFilter(self, obj, event):
        """Arrow-key navigation through TX history when cursor in input."""
        if obj is self.hexInput and event.type() == event.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
                idx = self.txTabs.currentIndex()
                widget = self.txTabWidgets.get(self.txTabs.tabText(idx))
                if not widget or widget.count() == 0:
                    return False
                count = widget.count()
                if event.key() == Qt.Key.Key_Up:
                    self._txHistoryIdx = min(self._txHistoryIdx + 1, count - 1)
                else:
                    self._txHistoryIdx = max(self._txHistoryIdx - 1, 0)
                # History is newest-first: the last list item is
                # the most recently sent
                item = widget.item(count - 1 - self._txHistoryIdx)
                if item:
                    widget.setCurrentItem(item)
                    data = item.data(Qt.ItemDataRole.UserRole)
                    if data is not None:
                        self.hexInput.setText(self._decodeForInput(data))
                return True
        return super().eventFilter(obj, event)

    def _loadTxLog(self) -> None:
        """Restore the history of sent commands from the file."""
        if not self._txLogPath.exists():
            return
        try:
            text = self._txLogPath.read_text(encoding="utf-8")
        except Exception:
            return
        # The file is read once: previously it was parsed
        # twice (two read_text calls).
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            # Parse: [timestamp] hexdata
            if not (line.startswith("[") and "]" in line):
                continue
            _, _, hexpart = line.partition("]")
            hexpart = hexpart.strip()
            try:
                data = bytes.fromhex(hexpart)
            except (ValueError, TypeError):
                continue
            ts = line[1:line.index("]")]
            self._tx_history.append(data)
            for codec, widget in self.txTabWidgets.items():
                if codec == "hex":
                    display = f"[{ts}] {hexpart}"
                else:
                    try:
                        display = f"[{ts}] {data.decode(codec, errors='replace')!r}"
                    except (LookupError, TypeError):
                        display = f"[{ts}] {data!r}"
                lw_item = QListWidgetItem(display)
                lw_item.setData(Qt.ItemDataRole.UserRole, data)
                widget.addItem(lw_item)
                while widget.count() > 200:
                    widget.takeItem(0)
        self._txHistoryIdx = -1
        # Deferred scroll: the widget must be rendered,
        # otherwise scroll bars are not up to date
        QTimer.singleShot(0, self._scrollTxToBottom)

    def _scrollTxToBottom(self) -> None:
        """Scroll all TX tabs to the last item."""
        for widget in self.txTabWidgets.values():
            widget.scrollToBottom()

    def _clearTxHistory(self):
        """Clear the history of sent messages."""
        for widget in self.txTabWidgets.values():
            widget.clear()
        # Otherwise, ArrowUp returns already "cleared" messages.
        self._tx_history.clear()
        self._txHistoryIdx = -1
        try:
            if self._txLogPath.exists():
                self._txLogPath.write_text("", encoding="utf-8")
        except Exception:
            pass

    def _clearRxTabs(self):
        """Clear all RX tabs."""
        for i in range(self.tabOutputs.count()):
            editor = self.tabOutputs.widget(i)
            if isinstance(editor, QPlainTextEdit):
                editor.setPlainText("")
        for tab in self.hub.tabs.values():
            tab.clear()

    def _copyRxTabs(self):
        """Copy contents of all RX tabs to clipboard."""
        chunks = []
        for i in range(self.tabOutputs.count()):
            editor = self.tabOutputs.widget(i)
            if isinstance(editor, QPlainTextEdit):
                text = editor.toPlainText()
                if text:
                    name = self.tabOutputs.tabText(i)
                    chunks.append(f"[{name}]\n{text}")
        if not chunks:
            self.statusBar().showMessage("RX console is empty, nothing to copy", 3000)
            return
        QApplication.clipboard().setText("\n\n".join(chunks))
        self.statusBar().showMessage("RX copied to clipboard", 3000)

    def _addTxToHistory(self, data: bytes):
        """Add a sent message to the TX history in all
        codecs and to the file."""
        from datetime import datetime
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        # Save to log file
        try:
            with open(self._txLogPath, "a", encoding="utf-8") as f:
                f.write(f"[{ts}] {bytes_to_hex(data)}\n")
        except Exception:
            pass
        for codec, widget in self.txTabWidgets.items():
            try:
                if codec == "hex":
                    display = f"[{ts}] {bytes_to_hex(data)}"
                else:
                    display = f"[{ts}] {data.decode(codec, errors='replace')!r}"
            except (LookupError, TypeError):
                display = f"[{ts}] {data!r}"
            lw_item = QListWidgetItem(display)
            lw_item.setData(Qt.ItemDataRole.UserRole, data)
            widget.addItem(lw_item)
            while widget.count() > 200:
                widget.takeItem(0)

    def _loadLastInterface(self):
        iface = self.config.get("last_interface", "")
        if iface not in self.plugins:
            return
        idx = self.cbInterface.findText(iface)
        if idx < 0:
            return
        if idx == self.cbInterface.currentIndex():
            # setCurrentIndex does not emit currentIndexChanged
            # — we apply manually
            self._rebuildParams()
            params = self.config.get_interface_params(iface)
            if params:
                self._applyParams(params)
        else:
            # _onInterfaceChanged itself rebuilds the parameters
            # and applies the saved ones
            self.cbInterface.setCurrentIndex(idx)

    # ---- Tray icon and system tray ----
    def _setupTrayIcon(self) -> None:
        """Window/application icon and tray icon for the
        whole time the app runs."""
        icon = load_app_icon()
        self.setWindowIcon(icon)
        QApplication.setWindowIcon(icon)

        if not is_tray_available():
            logger.warning("System tray unavailable — the tray icon will not be shown")
            return

        self._tray = QSystemTrayIcon(load_tray_icon(), self)
        # Unique objectName/tooltip: the desktop environment
        # groups icons by name, so the name must be ours,
        # not the generic "python3".
        self._tray.setObjectName(f"{APP_ID}-tray")
        self._tray.setToolTip(self._trayTooltip())

        menu = QMenu(self)
        actShow = QAction("Show Window", self)
        actShow.triggered.connect(self._restoreWindow)
        actHide = QAction("Hide in Tray", self)
        actHide.triggered.connect(self._hideToTray)
        actQuit = QAction("Exit", self)
        actQuit.triggered.connect(self._quitFromTray)
        menu.addAction(actShow)
        menu.addAction(actHide)
        menu.addSeparator()
        menu.addAction(actQuit)

        self._trayMenu = menu
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._onTrayActivated)
        self._tray.show()

        # Any status change (connection/disconnection/TCP server)
        # updates the tooltip
        self.statusBar().messageChanged.connect(lambda _text: self._updateTrayTooltip())

    def _trayTooltip(self) -> str:
        """Tooltip text for the tray icon, based on the current
        state.

        Starts with the application name: this signature lets
        the desktop environment distinguish our icon from
        icons of other programs.
        """
        plugin = self.current_plugin
        if plugin is not None and plugin.is_connected:
            return f"{APP_DISPLAY_NAME} — connected: {getattr(plugin, 'name', '?')}"
        if self._tcpServer is not None and self._tcpServer.isRunning():
            return f"{APP_DISPLAY_NAME} — TCP server on port {self._tcpServer.port}"
        return f"{APP_DISPLAY_NAME} — not connected"

    def _updateTrayTooltip(self) -> None:
        if self._tray is not None:
            self._tray.setToolTip(self._trayTooltip())

    def _onTrayActivated(self, reason) -> None:
        """Clicking the tray icon: show the window if
        hidden, otherwise hide it."""
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self.isVisible() and not self.isMinimized():
                self._hideToTray()
            else:
                self._restoreWindow()

    def _restoreWindow(self) -> None:
        """Show the window on top of the others (for
        the tray menu and clicking the icon)."""
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _hideToTray(self) -> None:
        """Hide the window, leaving the application running
        in the tray."""
        self.hide()

    def _quitFromTray(self) -> None:
        """Exit from the tray menu via closeEvent,
        so settings are preserved."""
        self.close()

    @staticmethod
    def _setComboText(combo: QComboBox, value) -> None:
        """Safely set the QComboBox value.

        setCurrentText()/setEditText() on a non-editable combo
        box silently do nothing if the item is not in the list;
        because of this the saved port/parameter was not displayed.
        """
        text = str(value)
        idx = combo.findText(text)
        if idx >= 0:
            combo.setCurrentIndex(idx)
        elif combo.isEditable():
            combo.setCurrentText(text)
        else:
            combo.addItem(text)
            combo.setCurrentIndex(combo.count() - 1)

    def _applyParams(self, params: dict):
        """Set widget values from dict."""
        self._paramSaveLock = True
        try:
            self._applyParamsLocked(params)
        finally:
            self._paramSaveLock = False

    def _applyParamsLocked(self, params: dict):
        """Set widget values from dict."""
        for key, (w, meta) in getattr(self, "_paramWidgets", {}).items():
            if key not in params:
                continue
            val = params[key]
            ptype = meta.get("type", "str")
            if ptype == "int":
                try:
                    w.setValue(int(val))
                except (ValueError, TypeError):
                    pass
            elif ptype == "float":
                try:
                    w.setValue(float(val))
                except (ValueError, TypeError):
                    pass
            elif ptype == "bool":
                w.setCurrentText("true" if val else "false")
            elif isinstance(w, QComboBox):
                self._setComboText(w, val)
            else:
                w.setText(str(val))

    def _onInterfaceChanged(self, idx: int):
        name = self.cbInterface.currentText()
        # Save the parameters of the previous mode. At startup
        # last_interface already points to the current interface,
        # so the overwrite wiped the values just created from defaults.
        current_params = self._collectParams()
        old_name = self.config.data.get("last_interface", "")
        if old_name and old_name != name and current_params:
            self.config.set_interface(old_name, current_params)
        self.btnScan.setVisible(name == "Serial")
        self._rebuildParams()
        # Load the saved parameters for the new mode
        params = self.config.get_interface_params(name)
        if params:
            self._applyParams(params)
        # Save the current interface selection
        self.config.data["last_interface"] = name
        self.config.save()

    def _scanPorts(self):
        from PyQt6.QtWidgets import QComboBox
        from plugins.serial_plugin import SerialInterface
        ports = SerialInterface.listPorts()
        if not ports:
            self.statusBar().showMessage("No serial ports found")
            return
        # Update the port dropdown
        if self._portCombo is not None:
            currentText = self._portCombo.currentText()
            self._paramSaveLock = True
            try:
                self._portCombo.clear()
                self._portCombo.addItems(ports)
                # Restore the selected/entered port manually
                self._setComboText(self._portCombo, currentText)
            finally:
                self._paramSaveLock = False
            self.statusBar().showMessage(f"Found {len(ports)} port(s): {', '.join(ports)}")
        else:
            # Fallback: replace the widget with a ComboBox
            old_w, meta = getattr(self, "_paramWidgets", {}).get("port", (None, None))
            if old_w is None:
                return
            row = self.paramsLayout.rowOf(old_w)
            if row < 0:
                return
            self.paramsLayout.takeAt(row)
            cb = QComboBox()
            cb.addItems(ports)
            self.paramsLayout.insertRow(row, QLabel("Port"), cb)
            self._paramWidgets["port"] = (cb, meta)
            self._portCombo = cb
            old_w.deleteLater()
            self._connectParamSignal(cb, "str")
            self.statusBar().showMessage(f"Found {len(ports)} port(s): {', '.join(ports)}")

    def _rebuildParams(self):
        """Recreate the parameter widgets.
        Programmatic changes are not saved."""
        self._paramSaveLock = True
        try:
            self._rebuildParamsLocked()
        finally:
            self._paramSaveLock = False

    def _rebuildParamsLocked(self):
        # Clean up TCP server checkbox if exists
        if hasattr(self, "chkTcpServer") and self.chkTcpServer:
            try:
                self.chkTcpServer.deleteLater()
            except RuntimeError:
                pass
            self.chkTcpServer = None

        while self.paramsLayout.count():
            child = self.paramsLayout.takeAt(0)
            if child.widget():
                try:
                    child.widget().deleteLater()
                except RuntimeError:
                    pass

        self._portCombo = None

        name = self.cbInterface.currentText()
        cls = self.plugins.get(name)
        if not cls:
            return
        schema = cls.parameters_schema or {}
        self._paramWidgets = {}
        for key, meta in schema.items():
            label = meta.get("label", key)
            default = meta.get("default", "")
            ptype = meta.get("type", "str")

            # Special handling for Serial "port" → dropdown with system ports
            if name == "Serial" and key == "port" and ptype == "str":
                from plugins.serial_plugin import SerialInterface
                ports = SerialInterface.listPorts()
                w = QComboBox()
                # The port can be selected or typed in manually
                # (/dev/ttyUSB9 etc.)
                w.setEditable(True)
                w.addItems(ports)
                # Restore the saved port (setEditText on a
                # non-editable combo box was silently ignored;
                # the saved port was lost)
                savedPort = self.config.get_interface_params(name).get("port")
                self._setComboText(w, savedPort or default or "")
                self._portCombo = w
                # Also save it in _paramWidgets for autosave
                self._paramWidgets[key] = (w, meta)
            elif ptype == "int":
                w = QSpinBox()
                w.setRange(-2_000_000_000, 2_000_000_000)
                w.setValue(int(default))
            elif ptype == "float":
                w = QDoubleSpinBox()
                w.setRange(-1e9, 1e9)
                w.setValue(float(default))
                w.setSingleStep(0.1)
            elif ptype == "bool":
                w = QComboBox()
                w.addItems(["true", "false"])
                w.setCurrentText("true" if default else "false")
            elif ptype == "combo":
                w = QComboBox()
                opts = meta.get("options", [])
                w.addItems(str(o) for o in opts)
                w.setCurrentText(str(default))
            else:
                w = QLineEdit(str(default))

            self.paramsLayout.addRow(QLabel(label), w)
            desc = meta.get("description", "")
            if desc:
                self.paramsLayout.addRow(QLabel(f"<i>{desc}</i>"))
            self._paramWidgets[key] = (w, meta)

            # Connect change signals for auto-save
            self._connectParamSignal(w, ptype)

        # --- TCP Server settings (vertical, inside paramsFrame) ---
        name = self.cbInterface.currentText()
        if name == "TCP":
            self.paramsLayout.addRow(QLabel(""))  # spacer
            self.chkTcpServer = QCheckBox("Enable TCP Server mode")
            self.chkTcpServer.setChecked(self._tcpServerMode)
            self.chkTcpServer.toggled.connect(self._onParamChanged)
            self.paramsLayout.addRow(self.chkTcpServer)
            self.spinServerPort = QSpinBox()
            self.spinServerPort.setRange(1, 65535)
            self.spinServerPort.setValue(self._tcpServerPort)
            self.spinServerPort.valueChanged.connect(self._onParamChanged)
            self.paramsLayout.addRow(QLabel("Port:"), self.spinServerPort)

    def _connectParamSignal(self, widget, ptype: str):
        """Connect a widget change signal to autosave."""
        if isinstance(widget, QComboBox):
            widget.currentIndexChanged.connect(self._onParamChanged)
            if widget.isEditable():
                # Entering a custom value (e.g. a port) does not
                # change currentIndex
                widget.editTextChanged.connect(self._onParamChanged)
        elif isinstance(widget, QLineEdit):
            widget.textEdited.connect(self._onParamChanged)
        elif isinstance(widget, QSpinBox):
            widget.valueChanged.connect(self._onParamChanged)
        elif isinstance(widget, QDoubleSpinBox):
            widget.valueChanged.connect(self._onParamChanged)

    def _onParamChanged(self):
        """Autosave the parameters of the current interface
        on any change."""
        if self._paramSaveLock:
            return
        name = self.cbInterface.currentText()
        if not name:
            return
        params = self._collectParams()
        # Save the TCP server mode (before set_interface,
        # which calls save() itself)
        if name == "TCP":
            chk = getattr(self, "chkTcpServer", None)
            spin = getattr(self, "spinServerPort", None)
            if isinstance(chk, QCheckBox):
                self.config.data["tcp_server_mode"] = chk.isChecked()
            if isinstance(spin, QSpinBox):
                self.config.data["tcp_server_port"] = spin.value()
        self.config.set_interface(name, params)

    def _collectParams(self) -> dict:
        out = {}
        for key, (w, meta) in getattr(self, "_paramWidgets", {}).items():
            ptype = meta.get("type", "str")
            if ptype == "int":
                out[key] = w.value()
            elif ptype == "float":
                out[key] = w.value()
            elif ptype == "bool":
                out[key] = w.currentText() == "true"
            else:
                out[key] = w.text() if isinstance(w, QLineEdit) else w.currentText()
        # TCP Server specific
        name = self.cbInterface.currentText()
        chk = getattr(self, "chkTcpServer", None)
        if isinstance(chk, QCheckBox) and name == "TCP":
            out["tcp_server_mode"] = chk.isChecked()
            spin = getattr(self, "spinServerPort", None)
            if isinstance(spin, QSpinBox):
                out["tcp_server_port"] = spin.value()
        return out

    def _onConnect(self):
        if self._connecting:
            # Ignore a repeated click before the background
            # connect() finishes; otherwise two threads would
            # start for one port.
            self.statusBar().showMessage("Connecting...")
            return
        name = self.cbInterface.currentText()
        cls = self.plugins.get(name)
        if not cls:
            return
        params = self._collectParams()

        # Disconnecting
        if self.current_plugin and self.current_plugin.is_connected:
            self.current_plugin.disconnect()
            self.current_plugin = None
            self.btnConnect.setText("Connect")
            self.statusBar().showMessage(f"Disconnected {name}")
            return

        # Stopping the TCP server
        if self._tcpServer and self._tcpServer.isRunning():
            self._tcpServer.stop()
            self._tcpServer = None
            self.btnConnect.setText("Connect")
            self.statusBar().showMessage("TCP Server stopped")
            return

        # TCP Server mode
        chk = getattr(self, "chkTcpServer", None)
        spin = getattr(self, "spinServerPort", None)
        if isinstance(chk, QCheckBox) and chk.isChecked() and name == "TCP" and isinstance(spin, QSpinBox):
            self._startTcpServer()
            self.btnConnect.setText("Stop Server")
            self.statusBar().showMessage(f"TCP Server on port {spin.value()}")
            self.config.setInterface(name, params)
            return

        # Background connection — does not block the GUI
        logger.info("connecting to %s with params: %s", name, params)
        self._connecting = True
        self._connecting_name = name
        self.btnConnect.setEnabled(False)
        # Wait for the previous thread (if any) to finish,
        # so connections do not accumulate
        if self._connectThread is not None:
            try:
                self._connectThread.wait(1000)
            except RuntimeError:
                pass
        self._connectThread = _ConnectThread(cls, params)
        self._connectThread.finished.connect(self._onConnectFinished)
        self._connectThread.start()
        self.statusBar().showMessage(f"Connecting to {name}...")

    def _onConnectFinished(self, plugin, ok: bool, error: str):
        self._connecting = False
        self.btnConnect.setEnabled(True)
        name = self._connecting_name
        if ok and plugin:
            self.current_plugin = plugin
            self.btnConnect.setText("Disconnect")
            self.statusBar().showMessage(f"Connected {name}")
            self.config.setInterface(name, self._collectParams())
            logger.info("connected to %s", name)
        else:
            if plugin is not None:
                # Connection failed — release the plugin's resources
                try:
                    plugin.disconnect()
                except Exception:
                    pass
            logger.warning("connect failed: %s error: %s", name, error)
            QMessageBox.warning(self, "Connect failed", f"Cannot connect {name}: {error}")
        self._updateTrayTooltip()

    def _onDisconnectPlugin(self):
        """Called when the connection is lost (including automatically)."""
        plugin = self.current_plugin
        name = getattr(plugin, 'name', 'TCP')
        if plugin is not None:
            try:
                plugin.disconnect()
            except Exception:
                logger.error("disconnect failed", exc_info=True)
        self.current_plugin = None
        self.btnConnect.setText("Connect")
        self.statusBar().showMessage(f"Disconnected {name}")
        self._updateTrayTooltip()

    def _startTcpServer(self):
        spin = getattr(self, "spinServerPort", None)
        if isinstance(spin, QSpinBox):
            port = spin.value()
        else:
            port = self._tcpServerPort
        # A restart (e.g. after a port change) must not leave
        # a hanging thread that holds the old port.
        if self._tcpServer is not None:
            try:
                self._tcpServer.stop()
            except Exception as e:  # noqa: BLE001
                logger.warning("previous tcp server stop failed: %s", e)
            self._tcpServer = None
        self._tcpServerPort = port
        self._tcpServer = TcpServerThread(port, parent=self)
        self._tcpServer.signals.received.connect(self._onTcpReceive)
        self._tcpServer.signals.status.connect(self.statusBar().showMessage)
        self._tcpServer.signals.disconnected.connect(self._onTcpDisconnected)
        self._tcpServer.start()

    def _onTcpReceive(self, data: bytes):
        """Data received from the TCP client."""
        logger.info("TCP RX %d bytes: %s", len(data), repr(data))
        self.hub.feed(data, direction="RX")

    def _onTcpDisconnected(self):
        self.statusBar().showMessage("TCP Client disconnected")

    def _pollRead(self):
        """Poll the port from the GUI timer.

        Plugins read only the already available bytes
        (serial — via in_waiting, tcp/udp — after select),
        so the call does not block the GUI thread.
        Any transport error is handled here so the window
        does not freeze or crash, and the interface switches
        to the disconnected state.
        """
        # TCP Server Mode handled via onReceive
        if not self.current_plugin or not self.current_plugin.is_connected:
            if self.current_plugin and not self.current_plugin.is_connected:
                self._onDisconnectPlugin()
            return
        try:
            n = self.current_plugin.available()
        except Exception as e:  # noqa: BLE001 — GUI protection from plugin errors
            logger.warning("port available() failed: %s", e)
            self._onDisconnectPlugin()
            return
        if n is None or n == 0:
            return
        try:
            data = self.current_plugin.read(4096)
        except (BlockingIOError, OSError) as e:
            logger.warning("port read failed: %s", e)
            data = b""
        except Exception as e:  # noqa: BLE001 — plugin must not break GUI
            logger.warning("port read failed: %s", e)
            self._onDisconnectPlugin()
            return
        if data:
            self.hub.feed(data, direction="RX")

    def _send(self):
        """Send data using the selected codec."""
        # Spaces are not stripped: in hex mode "AA BB"
        # and "AABB" are equivalent, while in text mode
        # spaces are part of the message.
        text = self.hexInput.text()
        if not text:
            return
        codec = self.cbSendCodec.currentText()
        try:
            if codec == "hex":
                data = hex_to_bytes(text)
            else:
                data = text.encode(codec)
        except (ValueError, LookupError) as e:
            QMessageBox.warning(self, "Encode error", str(e))
            return
        self._doSend(data, text)

    def _doSend(self, data: bytes, rawText: str):
        eol = self._eolBytes()
        data_with_eol = data + eol if self.chkCrlf.isChecked() else data

        try:
            if self.current_plugin and self.current_plugin.is_connected:
                n = self.current_plugin.write(data_with_eol)
            elif self._tcpServer and self._tcpServer.has_client():
                n = self._tcpServer.send(data_with_eol)
            else:
                # Previously nothing happened here silently
                self.statusBar().showMessage("Not connected — nothing sent")
                return
        except Exception as e:  # noqa: BLE001 — plugin must not break GUI
            logger.exception("send failed")
            self.statusBar().showMessage(f"Send error: {e}")
            return
        if not n:
            self.statusBar().showMessage("Send failed: 0 bytes written")
            return
        self._addTxToHistory(data)
        self._txHistoryIdx = -1

        # Clear the input field
        if isinstance(self.hexInput, QLineEdit):
            self.hexInput.clear()

    def closeEvent(self, event):
        self._timer.stop()
        # Remove the tray icon immediately, otherwise it
        # would remain visible after exit
        if self._tray is not None:
            self._tray.hide()
        # 1) Plugin: stop it correctly first
        # (on_stop calls the plugin itself; the base
        # implementation checks _connected).
        plugin = self.current_plugin
        if plugin is not None:
            # Remember the state before on_stop():
            # the base implementation itself calls
            # disconnect(), after which is_connected would
            # always be False and parameters not saved.
            was_connected = plugin.is_connected
            try:
                plugin.on_stop()
            except Exception as e:  # noqa: BLE001
                logger.warning("plugin on_stop failed: %s", e)
            if was_connected:
                # Save the current interface parameters
                try:
                    self.config.setInterface(
                        self.cbInterface.currentText(), self._collectParams()
                    )
                except Exception as e:  # noqa: BLE001
                    logger.warning("config save on exit failed: %s", e)
                try:
                    plugin.disconnect()
                except Exception as e:  # noqa: BLE001
                    logger.warning("disconnect on exit failed: %s", e)
            self.current_plugin = None

        # 2) Background connection thread — wait for completion
        if self._connectThread is not None:
            self._connectThread.wait(2000)

        # 3) TCP server
        if self._tcpServer:
            try:
                self._tcpServer.stop()
            except Exception as e:  # noqa: BLE001
                logger.warning("tcp server stop failed: %s", e)
            self._tcpServer = None

        # 4) Geometry and config are always saved
        # (previously only when connected, i.e. usually
        # not saved).
        g = self.geometry()
        self.config.data["window"] = {"width": g.width(), "height": g.height()}
        try:
            self.config.save()
        except Exception as e:  # noqa: BLE001
            logger.warning("config save on exit failed: %s", e)
        event.accept()
