"""Sanitize extracted text before it's stored.

PDFs (and the odd web page) can yield NUL (0x00) and other C0 control
characters. Postgres ``text`` columns reject NUL outright, and control chars
cause trouble in the PDF text layer and JSON too — so we strip them at the
extraction boundary, keeping only tab, newline and carriage return.
"""


def clean_text(text: str) -> str:
    return "".join(ch for ch in text if ch in ("\t", "\n", "\r") or ch >= " ")
