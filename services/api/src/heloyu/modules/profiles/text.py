"""Free text people write about themselves: tidy it, and refuse characters that can disguise text.

Refused: control characters, and the bidirectional override and isolate controls (U+202A-U+202E,
U+2066-U+2069), which can make text display differently from what it says. Kept: the zero-width
non-joiner and joiner (U+200C, U+200D), which Persian, Kurdish and emoji need.
"""

import unicodedata

_BIDI_CONTROLS = {chr(code) for code in (*range(0x202A, 0x202F), *range(0x2066, 0x206A))}
_ALLOWED_FORMAT = {"\u200c", "\u200d"}


def clean(text: str) -> str:
    """NFC, trimmed, inner whitespace collapsed to single spaces."""
    return " ".join(unicodedata.normalize("NFC", text).split())


def problem(text: str) -> str | None:
    for char in text:
        if char in _BIDI_CONTROLS:
            return "hidden_characters"
        category = unicodedata.category(char)
        if category == "Cc" or (category == "Cf" and char not in _ALLOWED_FORMAT):
            return "hidden_characters"
    return None
