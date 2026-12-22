""" "Usually free" as real hours: each person's local windows converted to UTC with their IANA time zone,
for the actual week in question, so daylight saving is honoured on both sides."""

from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from heloyu.modules.matching.engine.rules import WEEKEND_HOURS, WINDOWS


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")  # an unknown zone is treated as UTC, never as "free all the time"


@lru_cache(maxsize=4096)
def utc_hours(free: frozenset[str], timezone: str, week_of: date) -> frozenset[datetime]:
    """The UTC hour starts in the seven local days from `week_of` that fall in the person's windows."""
    zone = _zone(timezone)
    hours: set[datetime] = set()
    for offset in range(7):
        day = week_of + timedelta(days=offset)
        local_hours: set[int] = set()
        for window in free & WINDOWS.keys():
            start, end = WINDOWS[window]
            local_hours.update(range(start, end))
        if "weekends" in free and day.weekday() >= 5:
            local_hours.update(range(*WEEKEND_HOURS))
        for hour in local_hours:
            local = datetime(day.year, day.month, day.day, hour, tzinfo=zone)
            # A local hour that doesn't exist (the spring-forward gap) folds onto the real one; that's fine.
            hours.add(local.astimezone(UTC).replace(minute=0, second=0, microsecond=0))
    return frozenset(hours)


def overlap(
    a_free: frozenset[str], a_zone: str, b_free: frozenset[str], b_zone: str, on: date
) -> float | None:
    """The share of the smaller person's free hours that the other shares; None when either didn't say."""
    if not a_free or not b_free:
        return None
    a = utc_hours(a_free, a_zone, on)
    b = utc_hours(b_free, b_zone, on)
    smaller = min(len(a), len(b))
    return len(a & b) / smaller if smaller else None
