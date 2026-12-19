"""Age eligibility from a date of birth (ACC-02). Pure functions; no storage."""

from datetime import date

OLDEST_PLAUSIBLE_AGE = 120


def age_on(date_of_birth: date, today: date) -> int:
    had_birthday = (today.month, today.day) >= (date_of_birth.month, date_of_birth.day)
    return today.year - date_of_birth.year - (0 if had_birthday else 1)


def date_of_birth_problem(date_of_birth: date, today: date, minimum_age: int) -> str | None:
    """A machine code describing why the date can't be accepted, or None if the person is eligible."""
    if date_of_birth > today:
        return "date_in_future"
    age = age_on(date_of_birth, today)
    if age > OLDEST_PLAUSIBLE_AGE:
        return "date_implausible"
    if age < minimum_age:
        return "under_minimum_age"
    return None
