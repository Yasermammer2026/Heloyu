from pathlib import Path

from tests.support.critical_coverage import main, tally

REPORT = """<?xml version="1.0" ?>
<coverage><packages><package><classes>
<class filename="src/heloyu/core/auth.py"><lines>
<line number="1" hits="1"/><line number="2" hits="1" branch="true" condition-coverage="100% (2/2)"/>
</lines></class>
<class filename="modules/auth/service.py"><lines>
<line number="1" hits="0"/><line number="2" hits="1" branch="true" condition-coverage="50% (1/2)"/>
</lines></class>
<class filename="modules/accounts/models.py"><lines><line number="1" hits="1"/></lines></class>
<class filename="modules/languages/service.py"><lines><line number="1" hits="1"/></lines></class>
<class filename="modules/profiles/service.py"><lines><line number="1" hits="1"/></lines></class>
<class filename="modules/questions/service.py"><lines><line number="1" hits="1"/></lines></class>
<class filename="modules/enrichment/service.py"><lines><line number="1" hits="1"/></lines></class>
<class filename="modules/matching/service.py"><lines><line number="1" hits="1"/></lines></class>
<class filename="modules/introductions/service.py"><lines><line number="1" hits="1"/></lines></class>
<class filename="modules/universities/service.py"><lines><line number="1" hits="1"/></lines></class>
<class filename="modules/safety/service.py"><lines><line number="1" hits="1"/></lines></class>
<class filename="modules/privacy/service.py"><lines><line number="1" hits="1"/></lines></class>
<class filename="modules/staff/service.py"><lines><line number="1" hits="1"/></lines></class>
<class filename="modules/admin/service.py"><lines><line number="1" hits="1"/></lines></class>
<class filename="modules/health/router.py"><lines><line number="1" hits="0"/></lines></class>
</classes></package></packages></coverage>
"""


def test_tally_counts_lines_and_branches_for_matching_files(tmp_path: Path) -> None:
    report = tmp_path / "coverage.xml"
    report.write_text(REPORT)
    result, files = tally(report, ("core/auth.py", "modules/auth/"))
    assert files == ["core/auth.py", "modules/auth/service.py"]
    assert (result.lines, result.lines_hit, result.branches, result.branches_hit) == (4, 3, 4, 3)


def test_gate_fails_below_ninety_percent_and_passes_above(tmp_path: Path) -> None:
    report = tmp_path / "coverage.xml"
    report.write_text(REPORT)
    assert main(report) == 1
    report.write_text(
        REPORT.replace(
            'hits="0"/><line number="2" hits="1" branch="true" condition-coverage="50% (1/2)"',
            'hits="1"/><line number="2" hits="1" branch="true" condition-coverage="100% (2/2)"',
        )
    )
    assert main(report) == 0


def test_missing_report_is_an_error(tmp_path: Path) -> None:
    assert main(tmp_path / "absent.xml") == 2
