"""Тесты hex_lexer."""
import pytest
from core.hex_lexer import hex_to_bytes, bytes_to_hex, format_ascii


class TestHexToBytes:
    def test_empty(self):
        assert hex_to_bytes("") == b""

    def test_simple(self):
        assert hex_to_bytes("01 02 FF") == bytes([1, 2, 255])

    def test_no_spaces(self):
        assert hex_to_bytes("AABB") == bytes([0xAA, 0xBB])

    def test_lowercase(self):
        assert hex_to_bytes("aa bb") == bytes([0xAA, 0xBB])

    def test_mixed(self):
        assert hex_to_bytes("0A 1b 2C") == bytes([0x0A, 0x1B, 0x2C])

    def test_invalid_raises(self):
        with pytest.raises(ValueError):
            hex_to_bytes("GG")  # not hex


class TestBytesToHex:
    def test_empty(self):
        assert bytes_to_hex(b"") == ""

    def test_default_sep(self):
        assert bytes_to_hex(bytes([1, 255])) == "01 FF"

    def test_custom_sep(self):
        assert bytes_to_hex(bytes([1, 2]), sep=":") == "01:02"


class TestFormatAscii:
    def test_printable(self):
        assert format_ascii(b"Hi!") == "Hi!"

    def test_non_printable(self):
        assert format_ascii(b"\x00\x07\x7F") == "..."
