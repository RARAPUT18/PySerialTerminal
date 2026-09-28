"""
Загрузка плагинов из plugins/*.py.
Без Qt-зависимостей — используется и в Qt, и в CLI.
"""
import importlib
import logging
from pathlib import Path
from typing import Dict, Type

from plugin_base import BasePortInterface

logger = logging.getLogger(__name__)


class PluginLoader:
    """Загрузка плагинов из plugins/*.py."""

    @staticmethod
    def discover() -> Dict[str, Type[BasePortInterface]]:
        plugins: Dict[str, Type[BasePortInterface]] = {}
        plugins_dir = Path(__file__).resolve().parent / "plugins"
        if not plugins_dir.exists():
            return plugins
        for f in sorted(plugins_dir.glob("*.py")):
            if f.name.startswith("_"):
                continue
            module_name = f"plugins.{f.stem}"
            try:
                mod = importlib.import_module(module_name)
                for attr in dir(mod):
                    cls = getattr(mod, attr)
                    if (
                        isinstance(cls, type)
                        and issubclass(cls, BasePortInterface)
                        and cls is not BasePortInterface
                    ):
                        plugins[cls.name] = cls
                logger.info("loaded plugin: %s", module_name)
            except Exception as e:
                logger.error("failed to load plugin %s: %s", module_name, e)
        return plugins
