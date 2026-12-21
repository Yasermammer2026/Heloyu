"""Search keys: a name and a query typed any reasonable way must meet (LAN-01, EN/AR)."""

import importlib.util
import re
from pathlib import Path
from types import ModuleType

import pytest

from heloyu.modules.languages.search import contains_pattern, search_key

MIGRATION = (
    Path(__file__).resolve().parents[3]
    / "migrations"
    / "versions"
    / "0002_language_catalogue_and_waitlist.py"
)


@pytest.mark.parametrize(
    ("typed", "stored"),
    [
        ("espanol", "Español"),
        ("DEUTSCH", "Deutsch"),
        ("francais", "Français"),
        ("tieng viet", "Tiếng Việt"),
        ("cestina", "Čeština"),
        ("العربيه", "العربية"),  # ta marbuta typed as ha
        ("الاسبانية", "الإسبانية"),  # hamza seat left out
        ("عربى", "عربي"),  # alef maqsura for ya
        ("العَرَبِيَّة", "العربية"),  # short vowels and shadda
        ("العـــربية", "العربية"),  # tatweel
        ("فارسي", "فارسی"),  # Arabic ya for the Persian letter
        ("كوردي", "کوردی"),  # Arabic kaf and ya for the Persian letters
        ("norsk  bokmal", "Norsk bokmål"),
        ("levantine-arabic", "Levantine Arabic"),
    ],
)
def test_typed_queries_meet_stored_names(typed: str, stored: str) -> None:
    assert search_key(typed) == search_key(stored)


def test_scripts_without_case_or_accents_are_kept_as_they_are() -> None:
    assert search_key("日本語") == "日本語"
    assert search_key("한국어") == "한국어"
    assert search_key("русский") == search_key("РУССКИЙ")  # letters with marks fold alike (й as и)


def test_blank_input_gives_an_empty_key() -> None:
    assert search_key("   ") == ""
    assert search_key("") == ""


def test_like_wildcards_in_a_query_are_matched_literally() -> None:
    assert contains_pattern("50%_off\\") == "%50\\%\\_off\\\\%"


def _migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0002", MIGRATION)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_seed_catalogue_is_consistent() -> None:
    migration = _migration()
    catalogue = migration.CATALOGUE
    codes = [entry[0] for entry in catalogue]
    assert len(codes) == len(set(codes)), "duplicate codes"
    roots = {code for code, parent, *_ in catalogue if parent is None}
    for code, parent, script, direction, native, english, arabic in catalogue:
        assert re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*", code), code
        assert parent is None or parent in roots, f"{code}: unknown parent {parent}"
        assert re.fullmatch(r"[A-Z][a-z]{3}", script), code
        assert direction == ("rtl" if script in {"Arab", "Hebr"} else "ltr"), code
        assert native, code
        assert english, code
        assert arabic, code
        names = [*native, *english, *arabic]
        assert all(0 < len(name) <= 100 and len(search_key(name)) <= 100 for name in names), code
    assert {"en", "ar"} == migration.OPEN, "only English and Arabic open at launch (LAN-04)"
    assert {"es", "fr", "de", "ru", "arz", "apc"} <= set(codes), "V3 p. 4 and LAN-04 languages"
