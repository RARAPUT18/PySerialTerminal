"""Decoder tests — multi-codec output."""
from core.decoder import CodecTab, MultiCodecHub


class TestCodecTab:
    def test_utf8_decode(self):
        tab = CodecTab("t", "utf-8")
        tab.feed("Hello".encode("utf-8"))
        assert "Hello" in tab.get_text()

    def test_cp1251_decode(self):
        tab = CodecTab("t", "cp1251")
        tab.feed("Hello".encode("cp1251"))
        assert "Hello" in tab.get_text()

    def test_errors_replacement(self):
        tab = CodecTab("t", "ascii")
        tab.feed(b"\xff\xfe")
        assert "�" in tab.get_text()

    def test_max_lines(self):
        tab = CodecTab("t", "utf-8", max_lines=2)
        tab.feed(b"line1\nline2\nline3\n")
        assert tab.get_text().count("line") == 2
        assert "line1" not in tab.get_text()

    def test_partial_line_is_not_duplicated(self):
        """A line without \\n is buffered, not duplicated
        when more data arrives."""
        tab = CodecTab("t", "utf-8")
        tab.feed(b"hel")
        tab.feed(b"lo\n")
        text = tab.get_text()
        # Timestamps/direction labels remain, but the data
        # must not be duplicated
        assert "helhel" not in text
        assert text.count("hel") == 1
        assert text.count("lo\n") == 1
        assert text.endswith("lo\n")
        assert tab.get_text() == text  # a repeated call does not change the output

    def test_clear_resets_buffer(self):
        """clear() must reset both lines and the unclosed tail."""
        tab = CodecTab("t", "utf-8")
        tab.feed(b"abc\ndef")
        tab.clear()
        assert tab.get_text() == ""
        tab.feed(b"XY\n")
        assert "abc" not in tab.get_text()
        assert tab.get_text().endswith("XY\n")


class TestMultiCodecHub:
    def test_add_remove(self):
        hub = MultiCodecHub()
        t = hub.add_tab("u", "utf-8")
        assert "u" in hub.tabs
        assert t is hub.tabs["u"]
        hub.remove_tab("u")
        assert "u" not in hub.tabs

    def test_feed_broadcast(self):
        hub = MultiCodecHub()
        t1 = hub.add_tab("u", "utf-8")
        t2 = hub.add_tab("c", "cp1251")
        data = "ABC".encode("utf-8")
        hub.feed(data)
        assert "ABC" in t1.get_text()
        assert "ABC" in t2.get_text()

    def test_default_tabs(self):
        hub = MultiCodecHub()
        hub.default_tabs()
        assert set(hub.tabs.keys()) == {"utf-8", "cp1251", "hex"}
