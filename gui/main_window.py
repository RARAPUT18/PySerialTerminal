"""
Python Universal Terminal — графический интерфейс.
Содержит класс MainWindow с описанием UI и логикой работы.
"""
import socket
import sys
import threading
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# Для импорта модулей из plugins (родительский каталог)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QComboBox, QPushButton, QGroupBox, QLabel, QLineEdit,
    QPlainTextEdit, QSplitter, QTabWidget, QMenuBar, QStatusBar,
    QSpinBox, QDoubleSpinBox, QFormLayout, QMessageBox, QCheckBox,
    QListWidget, QListWidgetItem,
)
from PyQt6.QtGui import QAction, QTextCursor
from PyQt6.QtCore import Qt, QTimer, QThread, QObject, pyqtSignal

from config import AppConfig
from plugin_base import BasePortInterface
from plugin_loader import PluginLoader
from core.decoder import MultiCodecHub, CodecTab
from core.hex_lexer import hex_to_bytes, bytes_to_hex


class TcpServerSignals(QObject):
    received = pyqtSignal(bytes)
    status = pyqtSignal(str)
    disconnected = pyqtSignal()


class TcpServerThread(QThread):
    """TCP-сервер в отдельном потоке Qt — сигналы безопасны для GUI."""

    def __init__(self, port: int, parent=None):
        super().__init__(parent)
        self.port = port
        self.signals = TcpServerSignals()
        self._stop = threading.Event()
        self._server: socket.socket | None = None
        self._client: socket.socket | None = None

    def run(self):
        self._server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server.bind(("0.0.0.0", self.port))
        self._server.listen(1)
        self._server.settimeout(0.5)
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


class _ConnectThread(QThread):
    """Фоновый поток для подключения — не блокирует GUI."""

    finished = pyqtSignal(object, bool, str)  # plugin, ok, error

    def __init__(self, cls, params: dict):
        super().__init__()
        self._cls = cls
        self._params = params
        self._error = ""

    def run(self):
        try:
            plugin = self._cls()
            ok = plugin.connect(self._params)
            self.finished.emit(plugin, ok, "")
        except Exception as e:
            self._error = str(e)
            self.finished.emit(None, False, str(e))


class MainWindow(QMainWindow):
    def __init__(self, config: AppConfig):
        super().__init__()
        self.config = config
        self.setWindowTitle("Python Universal Terminal")
        self.resize(
            config.data.get("window", {}).get("width", 1400),
            config.data.get("window", {}).get("height", 800),
        )

        self.plugins = PluginLoader.discover()
        self.current_plugin: BasePortInterface | None = None
        self.hub = MultiCodecHub()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._pollRead)


        # TCP Server mode
        self._tcpServer: TcpServerThread | None = None
        self._tcpServerMode = config.data.get("tcp_server_mode", False)
        self._tcpServerPort = config.data.get("tcp_server_port", 12345)

        # Serial port dropdown
        self._portCombo: QComboBox | None = None
        self._txHistoryIdx = -1
        self._tx_history: list[bytes] = []
        self._txLogPath = Path(__file__).resolve().parent.parent / "config" / "tx_log.txt"

        self._buildUi()
        self._loadLastInterface()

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

        # Кнопка скана (видна только для Serial)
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
        self.hexInput.setPlaceholderText("Введите текст или hex (01 02 FF)...")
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
        self.btnClearRx = QPushButton("Clear RX")
        self.btnClearRx.clicked.connect(self._clearRxTabs)
        rxLayout.addWidget(self.btnClearRx)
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

        # Создаём RX вкладки сразу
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
        """Создаёт RX вкладки кодеков (вызывается один раз при старте)."""
        for name in self.config.get("codecs", ["utf-8", "cp1251", "hex"]):
            tab = self.hub.add_tab(name, name)
            editor = QPlainTextEdit()
            editor.setReadOnly(True)
            editor.setMaximumBlockCount(2000)
            self.tabOutputs.addTab(editor, name)
            tab.line_received.connect(lambda line, n=name, w=editor: self._onRxLine(n, w, line))

    def _onRxUpdate(self, editor: QPlainTextEdit, text: str) -> None:
        """Append new lines and auto-scroll to bottom."""
        if not text:
            return
        # Normalize \r\n → \n для корректного сравнения с QPlainTextEdit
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

    def _onTxItemClicked(self, item: QListWidgetItem):
        """При клике на TX сообщение — заполняет поле ввода в выбранной кодировке."""
        data = item.data(Qt.ItemDataRole.UserRole)
        if data is None:
            return
        codec = self.cbSendCodec.currentText()
        try:
            if codec == "hex":
                display = bytes_to_hex(data)
            else:
                display = data.decode(codec, errors="replace")
        except (LookupError, TypeError):
            display = repr(data)
        self.hexInput.setText(display)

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
                # История Newest-first: последний элемент списка = последнее отправленное
                item = widget.item(count - 1 - self._txHistoryIdx)
                if item:
                    widget.setCurrentItem(item)
                    data = item.data(Qt.ItemDataRole.UserRole)
                    if data is not None:
                        codec = self.cbSendCodec.currentText()
                        try:
                            if codec == "hex":
                                display = bytes_to_hex(data)
                            else:
                                display = data.decode(codec, errors="replace")
                        except (LookupError, TypeError):
                            display = repr(data)
                        self.hexInput.setText(display)
                return True
        return super().eventFilter(obj, event)

    def _loadTxLog(self) -> None:
        """Восстанавливает историю отправленных команд из файла."""
        if not self._txLogPath.exists():
            return
        try:
            text = self._txLogPath.read_text(encoding="utf-8")
        except Exception:
            return
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            # Parse: [timestamp] hexdata
            if line.startswith("[") and "]" in line:
                _, _, hexpart = line.partition("]")
                hexpart = hexpart.strip()
                try:
                    data = bytes.fromhex(hexpart)
                except (ValueError, TypeError):
                    continue
                ts = line[1:line.index("]")]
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
        # Also load into CLI-style history for key nav
        try:
            raw = self._txLogPath.read_text(encoding="utf-8")
            for line in raw.splitlines():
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
        except Exception:
            pass
        self._txHistoryIdx = -1
        # Отложенная прокрутка — виджет должен быть отрисован, иначе scroll bars не актуальны
        QTimer.singleShot(0, self._scrollTxToBottom)

    def _scrollTxToBottom(self) -> None:
        """Прокручивает все TX-вкладки к последнему элементу."""
        for widget in self.txTabWidgets.values():
            widget.scrollToBottom()

    def _clearTxHistory(self):
        """Очистить историю отправленных сообщений."""
        for widget in self.txTabWidgets.values():
            widget.clear()
        self._txHistoryIdx = -1
        try:
            if self._txLogPath.exists():
                self._txLogPath.write_text("", encoding="utf-8")
        except Exception:
            pass

    def _clearRxTabs(self):
        """Очистить все RX вкладки."""
        for i in range(self.tabOutputs.count()):
            editor = self.tabOutputs.widget(i)
            if isinstance(editor, QPlainTextEdit):
                editor.setPlainText("")
        for tab in self.hub.tabs.values():
            tab.lines.clear()

    def _addTxToHistory(self, data: bytes):
        """Добавляет отправленное сообщение в историю TX во всех кодировках и в файл."""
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
        if iface in self.plugins:
            idx = self.cbInterface.findText(iface)
            if idx >= 0:
                self.cbInterface.setCurrentIndex(idx)
                self._rebuildParams()
                # Загружаем сохранённые параметры для этого режима
                params = self.config.get_interface_params(iface)
                if params:
                    self._applyParams(params)

    def _applyParams(self, params: dict):
        """Устанавливает значения виджетов из dict."""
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
                w.setCurrentText(str(val))
            else:
                w.setText(str(val))

    def _onInterfaceChanged(self, idx: int):
        name = self.cbInterface.currentText()
        # Сохраняем текущие параметры предыдущего режима
        current_params = self._collectParams()
        old_name = self.config.data.get("last_interface", "")
        if old_name and current_params:
            self.config.set_interface(old_name, current_params)
        self.btnScan.setVisible(name == "Serial")
        self._rebuildParams()
        # Загружаем сохранённые параметры для нового режима
        params = self.config.get_interface_params(name)
        if params:
            self._applyParams(params)
        # Сохраняем текущий выбор интерфейса
        self.config.data["last_interface"] = name
        self.config.save()

    def _scanPorts(self):
        from PyQt6.QtWidgets import QComboBox
        from plugins.serial_plugin import SerialInterface
        ports = SerialInterface.listPorts()
        if not ports:
            self.statusBar().showMessage("No serial ports found")
            return
        # Обновляем dropdown портов
        if self._portCombo is not None:
            currentText = self._portCombo.currentText()
            self._portCombo.clear()
            self._portCombo.addItems(ports)
            # Восстанавливаем выбранный порт, если он ещё в списке
            if currentText in ports:
                self._portCombo.setCurrentText(currentText)
            self.statusBar().showMessage(f"Found {len(ports)} port(s): {', '.join(ports)}")
        else:
            # Fallback: заменяем виджет на ComboBox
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
                w.addItems(ports)
                # Восстановить сохранённый порт
                savedPort = self.config.get_interface_params(name).get("port")
                if savedPort:
                    idx = w.findText(str(savedPort))
                    if idx >= 0:
                        w.setCurrentIndex(idx)
                    else:
                        w.setEditText(str(savedPort))
                elif default:
                    w.setEditText(str(default))
                self._portCombo = w
                # Также сохраняем в _paramWidgets для автосохранения
                self._paramWidgets[key] = (w, meta)
                self._connectParamSignal(w, ptype)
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

        # --- TCP Server settings (внутри paramsFrame, столбиком) ---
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
        """Подключить сигнал изменения виджета к автосохранению."""
        if isinstance(widget, QComboBox):
            widget.currentIndexChanged.connect(self._onParamChanged)
        elif isinstance(widget, QLineEdit):
            widget.textEdited.connect(self._onParamChanged)
        elif isinstance(widget, QSpinBox):
            widget.valueChanged.connect(self._onParamChanged)
        elif isinstance(widget, QDoubleSpinBox):
            widget.valueChanged.connect(self._onParamChanged)

    def _onParamChanged(self):
        """Автосохранение параметров текущего интерфейса при любом изменении."""
        name = self.cbInterface.currentText()
        if not name:
            return
        params = self._collectParams()
        self.config.set_interface(name, params)
        # Сохраняем TCP server mode
        if name == "TCP":
            chk = getattr(self, "chkTcpServer", None)
            spin = getattr(self, "spinServerPort", None)
            if isinstance(chk, QCheckBox):
                self.config.data["tcp_server_mode"] = chk.isChecked()
            if isinstance(spin, QSpinBox):
                self.config.data["tcp_server_port"] = spin.value()
        self.config.save()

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
        name = self.cbInterface.currentText()
        cls = self.plugins.get(name)
        if not cls:
            return
        params = self._collectParams()

        # Отключение
        if self.current_plugin and self.current_plugin.is_connected:
            self.current_plugin.disconnect()
            self.current_plugin = None
            self.btnConnect.setText("Connect")
            self.statusBar().showMessage(f"Disconnected {name}")
            return

        # Остановка TCP Server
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
            self.config.setInterface(name, {**params, "tcp_server_mode": True, "tcp_server_port": spin.value()})
            return

        # Фоновое подключение — не блокирует GUI
        logger.info("connecting to %s with params: %s", name, params)
        self._connecting_name = name
        self._connectThread = _ConnectThread(cls, params)
        self._connectThread.finished.connect(self._onConnectFinished)
        self._connectThread.start()
        self.statusBar().showMessage(f"Connecting to {name}...")

    def _onConnectFinished(self, plugin, ok: bool, error: str):
        name = self._connecting_name
        if ok and plugin:
            self.current_plugin = plugin
            self.btnConnect.setText("Disconnect")
            self.statusBar().showMessage(f"Connected {name}")
            self.config.setInterface(name, self._collectParams())
            logger.info("connected to %s", name)
        else:
            logger.warning("connect failed: %s error: %s", name, error)
            QMessageBox.warning(self, "Connect failed", f"Cannot connect {name}: {error}")

    def _startTcpServer(self):
        spin = getattr(self, "spinServerPort", None)
        if isinstance(spin, QSpinBox):
            port = spin.value()
        else:
            port = self._tcpServerPort
        self._tcpServerPort = port
        self._tcpServer = TcpServerThread(port, parent=self)
        self._tcpServer.signals.received.connect(self._onTcpReceive)
        self._tcpServer.signals.status.connect(self.statusBar().showMessage)
        self._tcpServer.signals.disconnected.connect(self._onTcpDisconnected)
        self._tcpServer.start()

    def _onTcpReceive(self, data: bytes):
        """Получены данные от TCP-клиента."""
        logger.info("TCP RX %d bytes: %s", len(data), repr(data))
        self.hub.feed(data, direction="RX")

    def _onTcpDisconnected(self):
        self.statusBar().showMessage("TCP Client disconnected")

    def _pollRead(self):
        # TCP Server чтение handled через onReceive
        if not self.current_plugin or not self.current_plugin.is_connected:
            return
        n = self.current_plugin.available()
        if n is None or n == 0:
            return
        try:
            data = self.current_plugin.read(4096)
        except (BlockingIOError, OSError):
            data = b""
        if data:
            self.hub.feed(data, direction="RX")

    def _send(self):
        """Отправка данных с выбранной кодировкой."""
        text = self.hexInput.text().strip()
        if not text:
            return
        codec = self.cbSendCodec.currentText()
        try:
            if codec == "hex":
                data = hex_to_bytes(text)
            else:
                data = text.encode(codec)
        except ValueError as e:
            QMessageBox.warning(self, "Encode error", str(e))
            return
        self._doSend(data, text)

    def _doSend(self, data: bytes, rawText: str):
        eol = self._eolBytes()
        data_with_eol = data + eol if self.chkCrlf.isChecked() else data

        # Timestamp
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

        # Decode with utf-8 only for log output (use data_with_eol for actual write)
        try:
            utf8_text = data_with_eol.decode("utf-8", errors="replace")
        except (LookupError, TypeError):
            utf8_text = repr(data_with_eol)

        if self.current_plugin and self.current_plugin.is_connected:
            n = self.current_plugin.write(data_with_eol)
            self._addTxToHistory(data)
            self._txHistoryIdx = -1
        elif self._tcpServer and self._tcpServer._client:
            n = self._tcpServer.send(data_with_eol)
            self._addTxToHistory(data)
            self._txHistoryIdx = -1
        # else: not connected — don't add to TX history

        # Очистка поля
        if isinstance(self.hexInput, QLineEdit):
            self.hexInput.clear()

    def closeEvent(self, event):
        self._timer.stop()
        if self.current_plugin:
            self.current_plugin.on_stop()
        if self._tcpServer:
            self._tcpServer.stop()
        g = self.geometry()
        self.config.data["window"] = {"width": g.width(), "height": g.height()}
        if self.current_plugin and self.current_plugin.is_connected:
            self.config.setInterface(
                self.current_plugin.name, self._collectParams()
            )
        self.config.save()
        event.accept()
