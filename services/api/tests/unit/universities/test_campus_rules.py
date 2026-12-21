"""Pure Campus Connect rules: address normalisation, domain matching candidates, keyed hashing."""

import pytest

from heloyu.core.config import Settings
from heloyu.core.errors import AppError
from heloyu.modules.universities.service import _domain_candidates, _keyed, normalise_email


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Lina.Moran@MAIL.Kestrel.Example", ("lina.moran@mail.kestrel.example", "mail.kestrel.example")),
        ("  a@kestrel.example  ", ("a@kestrel.example", "kestrel.example")),
        ("a@bücher.example", ("a@bücher.example", "xn--bcher-kva.example")),  # IDNA domains match as ASCII
    ],
)
def test_addresses_are_normalised(raw: str, expected: tuple[str, str]) -> None:
    assert normalise_email(raw) == expected


@pytest.mark.parametrize(
    "raw", ["", "lina", "lina@", "@kestrel.example", "a b@kestrel.example", "a@@x.example"]
)
def test_non_addresses_are_refused_with_a_field_error(raw: str) -> None:
    with pytest.raises(AppError) as caught:
        normalise_email(raw)
    assert caught.value.status_code == 422
    assert caught.value.fields == {"email": ["invalid"]}


def test_subdomains_match_their_parents_but_never_the_bare_top_level_domain() -> None:
    assert _domain_candidates("ward.med.kestrel.example") == [
        "ward.med.kestrel.example",
        "med.kestrel.example",
        "kestrel.example",
    ]
    assert _domain_candidates("kestrel.example") == ["kestrel.example"]
    assert _domain_candidates("localhost") == []


def test_hashes_depend_on_the_secret_and_the_purpose() -> None:
    one = Settings(_env_file=None, campus_hash_key="a" * 40)
    two = Settings(_env_file=None, campus_hash_key="b" * 40)
    assert _keyed(one, "email", "a@kestrel.example") == _keyed(one, "email", "a@kestrel.example")
    assert _keyed(one, "email", "a@kestrel.example") != _keyed(two, "email", "a@kestrel.example")
    assert _keyed(one, "email", "123456") != _keyed(one, "code:user", "123456")
    assert len(_keyed(one, "email", "x")) == 64
