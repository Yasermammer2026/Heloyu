from datetime import date

import pytest

from heloyu.core.errors import AppError
from heloyu.modules.accounts.eligibility import age_on, date_of_birth_problem
from heloyu.modules.accounts.service import check_date_of_birth

TODAY = date(2026, 12, 19)


@pytest.mark.parametrize(
    ("born", "expected"),
    [
        (date(2008, 12, 19), 18),  # 18th birthday today
        (date(2008, 12, 20), 17),  # 18th birthday tomorrow
        (date(2000, 1, 1), 26),
        (date(2004, 2, 29), 22),  # leap-day birthday, non-leap year
    ],
)
def test_age_on(born: date, expected: int) -> None:
    assert age_on(born, TODAY) == expected


def test_leap_day_birthday_counts_from_march_first_in_common_years() -> None:
    assert age_on(date(2008, 2, 29), date(2026, 2, 28)) == 17
    assert age_on(date(2008, 2, 29), date(2026, 3, 1)) == 18


@pytest.mark.parametrize(
    ("born", "problem"),
    [
        (date(2008, 12, 19), None),
        (date(2008, 12, 20), "under_minimum_age"),
        (date(2026, 12, 20), "date_in_future"),
        (date(1900, 1, 1), "date_implausible"),
        (date(1906, 12, 19), None),  # exactly 120
    ],
)
def test_date_of_birth_problem(born: date, problem: str | None) -> None:
    assert date_of_birth_problem(born, TODAY, 18) == problem


def test_check_date_of_birth_raises_a_field_error() -> None:
    with pytest.raises(AppError) as raised:
        check_date_of_birth(date(2010, 1, 1), 18, today=TODAY)
    assert raised.value.status_code == 422
    assert raised.value.fields == {"date_of_birth": ["under_minimum_age"]}
    check_date_of_birth(date(1990, 1, 1), 18, today=TODAY)
