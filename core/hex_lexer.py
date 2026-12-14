"""
Hex input / output.
Parses lines like "01 02 FF AA" -> bytes.
"""
import re
from typing import Optional


HEX_PATTERN = re.compile(r"(?:0[xX])?([0-9A-Fa-f]+)")


def hex_to_bytes(text: str) -> bytes:
    """Hex byte string -> bytes.

    Separators (spaces, commas, colons, dashes) and the ``0x`` prefix
    are ignored. An incomplete (odd) tail is an error, not a silent
    data loss: ``"0x123"`` used to be converted to ``b"\\x12"``.
    """
    clean = text.strip()
    if not clean:
        return b""
    digits = "".join(HEX_PATTERN.findall(clean))
    if not digits:
        raise ValueError(f"No hex bytes found in: {text!r}")
    if len(digits) % 2:
        raise ValueError(
            f"Invalid hex: odd number of hex digits ({len(digits)}) in {text!r}"
        )
    return bytes.fromhex(digits)


def bytes_to_hex(data: bytes, sep: str = " ") -> str:
    """bytes -> hex string (via sep)."""
    return sep.join(f"{b:02X}" for b in data)


def format_ascii(data: bytes) -> str:
    """ASCII representation (non-printable -> '.')."""
    out = []
    for b in data:
        if 32 <= b < 127:
            out.append(chr(b))
        else:
            out.append(".")
    return "".join(out)
