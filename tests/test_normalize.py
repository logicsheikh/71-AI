from dataset.processors.normalize import normalize_text


def test_normalize_nfc_composes_decomposed_sequences():
    assert normalize_text("cafe\u0301") == "café"
    # Bengali vowel sign E + AA composes to the precomposed O sign under NFC.
    assert normalize_text("\u09c7\u09be") == "\u09cb"
    # DDA + nukta is a composition exclusion: NFC leaves it decomposed.
    assert normalize_text("\u09a1\u09bc") == "\u09a1\u09bc"


def test_normalize_removes_control_zero_width_and_special_spaces():
    text = "\ufeffHello\u200b\u00a0world\u0007!\u2028"
    assert normalize_text(text) == "Hello world!"


def test_normalize_preserves_bangla_zwnj_zwj():
    text = "বাংলা\u200cভাষা\u200dপরীক্ষা"
    assert normalize_text(text) == text


def test_normalize_whitespace_and_blank_lines():
    text = "  line   one \t\n\n\n\nline two  \r\n"
    assert normalize_text(text) == "line one\n\nline two"


def test_normalize_non_string_returns_empty():
    assert normalize_text(None) == ""  # type: ignore[arg-type]
    assert normalize_text(123) == ""  # type: ignore[arg-type]
