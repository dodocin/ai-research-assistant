"""Text sanitizing: strip NUL/control chars Postgres can't store, keep newlines."""

from radar.extract.clean import clean_text


def test_strips_nul_and_control_chars_but_keeps_whitespace() -> None:
    raw = "hello\x00 world\x07\ttab\nnewline\rcr"
    cleaned = clean_text(raw)
    assert "\x00" not in cleaned
    assert "\x07" not in cleaned
    assert cleaned == "hello world\ttab\nnewline\rcr"


def test_leaves_normal_text_untouched() -> None:
    assert clean_text("A normal sentence.") == "A normal sentence."
