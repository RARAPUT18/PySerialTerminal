"""
Hex вввод / вывод.
Разбирает строки типа "01 02 FF AA" -> bytes.
"""
import re
from typing import Optional


HEX_PATTERN = re.compile(r"(?:0[xX])?([0-9A-Fa-f]+)")


def hex_to_bytes(text: str) -> bytes:
    """Строка hex-байтов -> bytes.

    Разделители (пробелы, запятые, двоеточия, дефисы) и префикс ``0x``
    игнорируются. Неполный (нечётный) хвост — ошибка, а не молчаливая
    потеря данных: ``"0x123"`` раньше превращался в ``b"\\x12"``.
    """
    clean = text.strip()
    if not clean:
        return b""
    digits = "".join(HEX_PATTERN.findall(clean))
    if not digits:
        raise ValueError(f"Не найдены hex-байты в: {text!r}")
    if len(digits) % 2:
        raise ValueError(
            f"Некорректный hex: нечётное число hex-цифр ({len(digits)}) в {text!r}"
        )
    return bytes.fromhex(digits)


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
