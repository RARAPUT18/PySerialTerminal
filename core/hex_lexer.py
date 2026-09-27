"""
Hex вввод / вывод.
Разбирает строки типа "01 02 FF AA" -> bytes.
"""
import re
from typing import Optional


HEX_PATTERN = re.compile(r"([0-9A-Fa-f]{2})")


def hex_to_bytes(text: str) -> bytes:
    """Строка hex-байтов (через пробел) -> bytes."""
    clean = text.strip()
    if not clean:
        return b""
    parts = HEX_PATTERN.findall(clean)
    if not parts:
        raise ValueError(f"Не найдены hex-байты в: {text!r}")
    return bytes(int(p, 16) for p in parts)


def bytes_to_hex(data: bytes, sep: str = " ") -> str:
    """bytes -> строка hex (через sep)."""
    return sep.join(f"{b:02X}" for b in data)


def format_ascii(data: bytes) -> str:
    """ASCII-представление (непечатаемые -> '.')."""
    out = []
    for b in data:
        if 32 <= b < 127:
            out.append(chr(b))
        else:
            out.append(".")
    return "".join(out)
