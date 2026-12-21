"""Search keys for language names in any script.

Names and queries go through the same normalisation, so a search matches however the person types:
- case and accents are ignored ("espanol" finds "Español", "DEUTSCH" finds "Deutsch");
- Arabic short vowels, tatweel and hamza seats are ignored; ta marbuta and ha, alef maqsura
  and ya, and the Persian ya and kaf count as the same letter
  ("العربيه" finds "العربية", "عربى" finds "عربي");
- hyphens, apostrophes and repeated spaces do not matter.
"""

import unicodedata

# Arabic and Persian letters and a typographic apostrophe, on purpose.
_LETTERS = str.maketrans(
    {"ة": "ه", "ى": "ي", "ی": "ي", "ک": "ك", "ـ": "", "-": " ", "'": "", "\u2019": ""}  # noqa: RUF001
)


def search_key(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(char for char in decomposed if unicodedata.category(char) != "Mn")
    stripped = unicodedata.normalize("NFC", stripped)  # recompose what has no marks, e.g. Hangul syllables
    return " ".join(stripped.translate(_LETTERS).casefold().split())


def contains_pattern(key: str) -> str:
    """A LIKE pattern matching `key` anywhere, with LIKE's own wildcards escaped (escape character '\\')."""
    escaped = key.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
