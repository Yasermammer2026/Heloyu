"""Report severity and the moderation case state machine (SAF-03)."""

import pytest

from heloyu.modules.safety import policies
from heloyu.modules.safety.models import CaseStatus, ReportCategory, Severity


def test_every_category_has_a_severity_and_the_gravest_are_urgent() -> None:
    assert set(policies.SEVERITY) == set(ReportCategory)
    assert policies.severity_of(ReportCategory.THREATS) == Severity.URGENT
    assert policies.severity_of(ReportCategory.UNDERAGE) == Severity.URGENT
    assert policies.severity_of(ReportCategory.SPAM) == Severity.LOW


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        (Severity.LOW, Severity.HIGH, Severity.HIGH),
        (Severity.URGENT, Severity.MEDIUM, Severity.URGENT),
        (Severity.MEDIUM, Severity.MEDIUM, Severity.MEDIUM),
    ],
)
def test_a_case_takes_the_higher_severity(a: Severity, b: Severity, expected: Severity) -> None:
    assert policies.higher(a, b) == expected


ALLOWED = {
    (CaseStatus.OPEN, CaseStatus.IN_REVIEW),
    (CaseStatus.OPEN, CaseStatus.DISMISSED),
    (CaseStatus.IN_REVIEW, CaseStatus.ACTIONED),
    (CaseStatus.IN_REVIEW, CaseStatus.DISMISSED),
    (CaseStatus.ACTIONED, CaseStatus.CLOSED),
    (CaseStatus.DISMISSED, CaseStatus.CLOSED),
    (CaseStatus.CLOSED, CaseStatus.IN_REVIEW),
}


@pytest.mark.parametrize("current", list(CaseStatus))
@pytest.mark.parametrize("target", list(CaseStatus))
def test_only_the_defined_moves_are_allowed(current: CaseStatus, target: CaseStatus) -> None:
    assert policies.can_move(current, target) == ((current, target) in ALLOWED)


def test_an_open_case_cannot_be_actioned_without_review() -> None:
    assert not policies.can_move(CaseStatus.OPEN, CaseStatus.ACTIONED)
    assert not policies.can_move(CaseStatus.OPEN, CaseStatus.CLOSED)
