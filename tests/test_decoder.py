"""Тесты decoder — многокодировочный вывод."""
from core.decoder import CodecTab, MultiCodecHub


class TestCodecTab:
    def test_utf8_decode(self):
        tab = CodecTab("t", "utf-8")
        tab.feed(b"hello \xd0\xbf\xd1\x80\xd0\xb8\xd0\xb2\xd0\xb5\xd1\x82")
        assert "привет" in tab.get_text()

    def test_cp1251_decode(self):
        tab = CodecTab("t", "cp1251")
        tab.feed("Привет".encode("cp1251"))
        assert "Привет" in tab.get_text()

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
        """Строка без \\n переносится в буфер, а не дублируется при догрузке."""
        tab = CodecTab("t", "utf-8")
        tab.feed(b"hel")
        tab.feed(b"lo\n")
        text = tab.get_text()
        # метки времени/направления остаются, но данных не должно дублироваться
        assert "helhel" not in text
        assert text.count("hel") == 1
        assert text.count("lo\n") == 1
        assert text.endswith("lo\n")
        assert tab.get_text() == text  # повторный вызов не меняет вывод

    def test_clear_resets_buffer(self):
        """clear() должен сбрасывать и строки, и незакрытый хвост."""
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
