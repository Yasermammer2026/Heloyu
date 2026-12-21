import pytest

from heloyu.modules.profiles.countries import countries, is_country
from heloyu.modules.profiles.text import clean, problem


def test_text_is_tidied() -> None:
    assert clean("  Night   shifts\n· sea swims ") == "Night shifts · sea swims"
    assert clean("e\u0301") == "é"  # composed (NFC)


@pytest.mark.parametrize(
    "text",
    ["Lina\u202eanil", "\u2066x\u2069", "bell\x07", "tab\there", "zero\u200bwidth", "\ufeffbom"],
)
def test_characters_that_disguise_text_are_refused(text: str) -> None:
    assert problem(text) == "hidden_characters"


PERSIAN_WITH_ZWNJ = "\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645"  # "I want", needs the ZWNJ


@pytest.mark.parametrize(
    "text", ["\u0644\u064a\u0646\u0627", PERSIAN_WITH_ZWNJ, "👩\u200d💻 coder", "Zoë", "李雷"]
)
def test_ordinary_text_in_any_script_is_accepted(text: str) -> None:
    assert problem(text) is None


def test_countries_are_iso_codes_named_per_locale() -> None:
    english = dict(countries("en"))
    arabic = dict(countries("ar"))
    assert english["IE"] == "Ireland"
    assert arabic["IE"] == "أيرلندا"
    assert english.keys() == arabic.keys()
    assert {"EA", "IC", "DG", "EU", "UN", "ZZ"}.isdisjoint(english)
    assert 245 <= len(english) <= 252
    assert is_country("EG")
    assert not is_country("EU")
    assert not is_country("XX")
    names = [name for _, name in countries("en")]
    assert names == sorted(names, key=str.casefold)
