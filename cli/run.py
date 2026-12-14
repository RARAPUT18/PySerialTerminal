"""
Run the CLI version of the terminal (Textual TUI).
Does not depend on PyQt6.

Usage:
    python -m cli.run
    python cli/run.py
"""
import sys
import logging
import logging.config
import yaml
from pathlib import Path

# Work from the project root
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

# Configure logging from YAML
LOGGING_YAML = _PROJECT_ROOT / "config" / "logging.yaml"
if LOGGING_YAML.exists():
    try:
        with open(LOGGING_YAML, "r", encoding="utf-8") as f:
            logging.config.dictConfig(yaml.safe_load(f))
    except Exception:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
else:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

from config import AppConfig
from cli.terminal import CliTerminal


def main() -> None:
    config_path = AppConfig.discover()
    config = AppConfig(config_path)
    app = CliTerminal(config)
    app.run()


if __name__ == "__main__":
    main()
