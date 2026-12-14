"""
Abstract interface for all transport plugins.
Each plugin is a module in plugins/*.py, exporting a class
inherited from BasePortInterface.
"""
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any


class BasePortInterface(ABC):
    """Base class for a transport plugin."""

    # Display name (for UI)
    name: str = "base"
    # Short description
    description: str = ""
    # List of parameters, which are needed for connecting
    # Format: {key: {"label": str, "type": str, "default": Any, "required": bool}}
    # type: "str" | "int" | "float" | "bool" | "combo"
    parameters_schema: Dict[str, Dict[str, Any]] = {}

    def __init__(self):
        self._connected = False

    @abstractmethod
    def connect(self, params: Dict[str, Any]) -> bool:
        """Connect using the given parameters."""
        ...

    @abstractmethod
    def disconnect(self) -> None:
        """Close the connection."""
        ...

    @abstractmethod
    def read(self, size: int = 4096) -> bytes:
        """Read data. Blocking or non-blocking — at the plugin's discretion."""
        ...

    @abstractmethod
    def write(self, data: bytes) -> int:
        """Write data. Return the number of bytes."""
        ...

    @abstractmethod
    def available(self) -> int:
        """Number of bytes available for reading (or -1 if unknown)."""
        ...

    @property
    def is_connected(self) -> bool:
        return self._connected

    # ---- Optional hooks ----
    def on_stop(self) -> None:
        """Called when the application is shutting down — for a clean disconnect."""
        if self._connected:
            self.disconnect()

    def format_rx(self, data: bytes) -> str:
        """Helper: hex dump of received data (for logs)."""
        return " ".join(f"{b:02X}" for b in data)
