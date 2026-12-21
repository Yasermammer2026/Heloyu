"""Export values become plain JSON (regression: a time of day, such as quiet hours, broke every export)."""

import json
import uuid
from datetime import UTC, date, datetime, time

from heloyu.modules.privacy.service import _plain


def test_every_stored_kind_of_value_becomes_json() -> None:
    values = {
        "time": time(23, 30),
        "date": date(1990, 1, 2),
        "datetime": datetime(2026, 12, 20, 9, 5, tzinfo=UTC),
        "id": uuid.UUID(int=1),
        "text": "نص",
        "number": 3,
        "flag": True,
        "nothing": None,
        "list": ["a"],
    }
    plain = {key: _plain(value) for key, value in values.items()}
    assert json.loads(json.dumps(plain, ensure_ascii=False)) == {
        "time": "23:30:00",
        "date": "1990-01-02",
        "datetime": "2026-12-20T09:05:00+00:00",
        "id": "00000000-0000-0000-0000-000000000001",
        "text": "نص",
        "number": 3,
        "flag": True,
        "nothing": None,
        "list": ["a"],
    }
