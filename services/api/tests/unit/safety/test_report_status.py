"""What a reporter sees of the case their report joined: never more than received, reviewing or closed."""

import pytest

from heloyu.modules.safety.models import CaseStatus
from heloyu.modules.safety.schemas import report_status


@pytest.mark.parametrize(
    ("case_status", "seen"),
    [
        (CaseStatus.OPEN, "received"),
        (CaseStatus.IN_REVIEW, "reviewing"),
        (CaseStatus.ACTIONED, "closed"),
        (CaseStatus.DISMISSED, "closed"),
        (CaseStatus.CLOSED, "closed"),
    ],
)
def test_reporters_see_only_three_states(case_status: CaseStatus, seen: str) -> None:
    assert report_status(case_status) == seen
