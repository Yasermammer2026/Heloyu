"""Stricter coverage for security- and privacy-critical code (AGENTS.md rule 15).

Reads coverage/coverage.xml (written by `make coverage`) and requires at least 90% of lines AND 90% of
branches in each critical area. Usage: python -m tests.support.critical_coverage
"""

import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

THRESHOLD = 0.90
REPORT = Path(__file__).resolve().parents[2] / "coverage" / "coverage.xml"

# Area name -> path prefixes inside the heloyu package. Extend as Phase 3 modules arrive.
CRITICAL: dict[str, tuple[str, ...]] = {
    "authentication": ("core/auth.py", "modules/auth/", "integrations/auth_provider/"),
    "accounts and eligibility": ("modules/accounts/",),
    "profiles, visibility, settings and consent": ("modules/profiles/", "modules/media/"),
    "questions about you (private answers)": ("modules/questions/",),
    "optional AI profile help: consent, jobs, stale results": ("modules/enrichment/", "modules/switches/"),
    "matching: hard filters, ranking, cache": ("modules/matching/",),
    "introductions: requests, offers, answers, expiry, endings, relationships": (
        "modules/introductions/",
        "modules/rooms/",
        "modules/test_people/",
    ),
    "waiting lists and contact consent": ("modules/languages/service.py", "modules/languages/router.py"),
    "campus membership and invites": ("modules/universities/service.py", "modules/universities/router.py"),
    "safety: blocks, reports, cases, restrictions, appeals": ("modules/safety/",),
    "privacy: consents, export, deletion, retention": ("modules/privacy/",),
    "staff: sign-in with TOTP, RBAC and administration": ("modules/staff/", "modules/admin/"),
}


@dataclass
class Tally:
    lines: int = 0
    lines_hit: int = 0
    branches: int = 0
    branches_hit: int = 0

    def line_rate(self) -> float:
        return self.lines_hit / self.lines if self.lines else 1.0

    def branch_rate(self) -> float:
        return self.branches_hit / self.branches if self.branches else 1.0


def tally(report: Path, prefixes: tuple[str, ...]) -> tuple[Tally, list[str]]:
    total, files = Tally(), []
    root = ET.parse(report).getroot()  # noqa: S314
    for cls in root.iter("class"):
        filename = cls.get("filename", "").replace("\\", "/").removeprefix("src/").removeprefix("heloyu/")
        if not filename.startswith(prefixes):
            continue
        files.append(filename)
        for line in cls.iter("line"):
            total.lines += 1
            total.lines_hit += int(line.get("hits", "0")) > 0
            coverage = line.get("condition-coverage")  # e.g. "50% (1/2)"
            if line.get("branch") == "true" and coverage:
                hit, of = coverage.split("(")[1].rstrip(")").split("/")
                total.branches += int(of)
                total.branches_hit += int(hit)
    return total, files


def main(report: Path = REPORT) -> int:
    if not report.exists():
        print(f"{report} not found; run `make coverage` first", file=sys.stderr)
        return 2
    failed = False
    for area, prefixes in CRITICAL.items():
        result, files = tally(report, prefixes)
        if not files:
            print(f"FAIL {area}: no files matched {prefixes}")
            failed = True
            continue
        ok = result.line_rate() >= THRESHOLD and result.branch_rate() >= THRESHOLD
        failed |= not ok
        lines = f"lines {result.line_rate():.1%} ({result.lines_hit}/{result.lines})"
        branches = f"branches {result.branch_rate():.1%} ({result.branches_hit}/{result.branches})"
        print(f"{'ok  ' if ok else 'FAIL'} {area}: {lines}, {branches}, {len(files)} files")
    if failed:
        print(f"Critical areas need at least {THRESHOLD:.0%} line and branch coverage.", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
