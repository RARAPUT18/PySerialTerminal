"""
Конфигурация: чтение/запись config.toml в папке программы.
Файл лежит рядом с main.py (или exe).
"""
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib  # type: ignore


class AppConfig:
    def __init__(self, config_path: Path):
        self.config_path = config_path
        self.data: Dict[str, Any] = {
            "last_interface": "",
            "interface_params": {},
            "codecs": ["utf-8", "cp1251", "hex"],
            "window": {"width": 1200, "height": 800},
            "crlf": True,
            "eol_type": "CRLF",  # CRLF | LF | CR
            "tcp_server_mode": False,
            "tcp_server_port": 12345,
            "history": {},  # iface_name -> [params dict]
        }
        if config_path.exists():
            self.load()

    # ---- filesystem ----
    @staticmethod
    def discover() -> Path:
        """Конфиг в папке config/ рядом с исполняемым файлом."""
        exe_dir = Path(sys.argv[0]).resolve().parent
        return exe_dir / "config" / "config.toml"

    def load(self) -> None:
        with open(self.config_path, "rb") as f:
            raw = tomllib.load(f)
        # Мержим, не теряя дефолты
        for k, v in raw.items():
            self.data[k] = v
        # Убираем codecs из interface_params если попал (старый формат)
        ip = self.data.get("interface_params", {})
        if isinstance(ip, dict) and "codecs" in ip:
            del ip["codecs"]

    def _toml_str(self, v: str) -> str:
        """Экранирует строку для TOML."""
        return v.replace("\\", "\\\\").replace('"', '\\"')

    def save(self) -> None:
        # tomli_w нет везде, пишем руками простым TOML-вей
        lines = []
        lines.append(f'last_interface = "{self._toml_str(self.data.get("last_interface", ""))}"')
        lines.append("")
        # interface_params (codecs хранится отдельно в корне)
        lines.append("[interface_params]")
        for k, v in self.data.get("interface_params", {}).items():
            if k == "codecs":
                continue
            if isinstance(v, str):
                lines.append(f'{k} = "{self._toml_str(v)}"')
            elif isinstance(v, bool):
                lines.append(f"{k} = {'true' if v else 'false'}")
            else:
                lines.append(f"{k} = {v!r}")
        lines.append("")
        # codecs (в корне, не в interface_params)
        codecs = self.data.get("codecs", [])
        lines.append(f'codecs = {list(codecs)!r}')
        lines.append("")
        # window
        w = self.data.get("window", {})
        lines.append("[window]")
        lines.append(f'width = {w.get("width", 1100)}')
        lines.append(f'height = {w.get("height", 700)}')
        lines.append("")
        with open(self.config_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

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
        clean = {k: v for k, v in params.items() if k != "codecs"}
        self.data["interface_params"] = clean
        # История по интерфейсам
        hist = self.data.setdefault("history", {})
        iface_hist = hist.get(iface_name, [])
        # Не дублить текущий набор
        if clean not in iface_hist:
            iface_hist.insert(0, clean)
            hist[iface_name] = iface_hist[:20]
        self.save()

    def get_history(self, iface_name: str) -> List[Dict[str, Any]]:
        return self.data.get("history", {}).get(iface_name, [])
