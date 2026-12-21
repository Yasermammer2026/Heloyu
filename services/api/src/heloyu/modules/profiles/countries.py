"""Countries for the self-declared home country (Country scope, ACC-06): ISO 3166-1 codes, names from CLDR.

This is where someone says home is, chosen by them. It is never inferred from location or IP and never
treated as nationality, and it is separate from a verified university's country (Campus Connect).
"""

from functools import cache

from babel import Locale

# CLDR regions that are not ISO 3166-1 countries (plus Kosovo, kept: people live there and say so).
_NOT_COUNTRIES = {"AC", "CP", "CQ", "DG", "EA", "IC", "TA", "EU", "EZ", "UN", "QO", "ZZ", "XA", "XB"}


@cache
def countries(locale: str) -> list[tuple[str, str]]:
    """(code, name) pairs sorted by name in `locale`."""
    names = Locale.parse(locale).territories
    pairs = [
        (code, name)
        for code, name in names.items()
        if len(code) == 2 and code.isalpha() and code not in _NOT_COUNTRIES
    ]
    return sorted(pairs, key=lambda pair: pair[1].casefold())


def is_country(code: str) -> bool:
    return code in dict(countries("en"))
