"""
Конфигурация: чтение/запись config.yaml в папке программы.
Файл лежит рядом с main.py (or exe).
"""
import sys
import logging
from pathlib import Path
from typing import Any, Dict

logger = logging.getLogger(__name__)

try:
    import yaml
except ModuleNotFoundError:
    sys.stderr.write("ERROR: PyYAML not installed. Run: pip install pyyaml\n")
    raise


DEFAULTS: Dict[str, Any] = {
    "last_interface": "",
    # Отдельные параметры для каждого режима — всегда сохраняются
    "serial_params": {},
    "tcp_params": {},
    "ssh_params": {},
    "udp_params": {},
    "codecs": ["utf-8", "cp1251", "hex"],
    "window": {"width": 1200, "height": 800},
    "crlf": True,
    "eol_type": "CRLF",  # CRLF | LF | CR
    "tcp_server_mode": False,
    "tcp_server_port": 12345,
}


def _merge_defaults(data: Dict[str, Any]) -> Dict[str, Any]:
    """Мержит загруженные данные с дефолтами — заполняет недостающие ключи."""
    merged = dict(DEFAULTS)
    for k, v in data.items():
        if k in merged and isinstance(merged[k], dict) and isinstance(v, dict):
            merged[k] = {**merged[k], **v}
        else:
            merged[k] = v
    return merged


class AppConfig:
    def __init__(self, config_path: Path):
        self.config_path = config_path
        self.data: Dict[str, Any] = dict(DEFAULTS)
        if config_path.exists():
            self.load()

    # ---- filesystem ----
    @staticmethod
    def discover() -> Path:
        """Конфиг в папке config/ рядом с main.py.

        Раньше путь брался из ``sys.argv[0]``: при запуске через
        ``python cli/run.py`` (или из IDE/тестов) конфиг уезжал в чужую
        папку и терялся. Теперь точка отсчёта — сам модуль config.py.
        """
        base_dir = Path(__file__).resolve().parent
        return base_dir / "config" / "config.yaml"

    def load(self) -> None:
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                raw = yaml.safe_load(f) or {}
        except Exception as e:
            logger.warning("config load failed (%s): %s", self.config_path, e)
            raw = {}
        if not isinstance(raw, dict):
            logger.warning("config root is %s, expected mapping — using defaults", type(raw).__name__)
            raw = {}
        self.data = _merge_defaults(raw)

    def save(self) -> None:
        """Атомарная запись: сначала .tmp, потом replace.

        Без этого падение/сбой питания посреди записи оставляло обрезанный
        YAML, который при следующем запуске молча заменялся дефолтами.
        """
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = self.config_path.parent / (self.config_path.name + ".tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                yaml.safe_dump(
                    self.data, f, default_flow_style=False,
                    allow_unicode=True, sort_keys=False,
                )
            tmp_path.replace(self.config_path)
        except OSError as e:
            logger.error("config save failed (%s): %s", self.config_path, e)

    # ---- convenience ----
    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.data[key] = value

    def setInterface(self, iface_name: str, params: Dict[str, Any]) -> None:
        """camelCase alias for set_interface."""
        self.set_interface(iface_name, params)

    def set_interface(self, iface_name: str, params: Dict[str, Any]) -> None:
        self.data["last_interface"] = iface_name
        # Ключ создаём всегда: раньше параметры сохранялись только для
        # интерфейсов, которые уже были в DEFAULTS, и новый плагин
        # (SSH Serial, Segger RTT, ...) терял настройки при перезапуске.
        key = f"{iface_name.lower()}_params"
        self.data[key] = dict(params)
        self.save()

    def get_interface_params(self, iface_name: str) -> Dict[str, Any]:
        """Возвращает копию сохранённых параметров для указанного режима."""
        key = f"{iface_name.lower()}_params"
        val = self.data.get(key)
        if isinstance(val, dict):
            return dict(val)
        return {}
