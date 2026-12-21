"""Test-only data for the admin end-to-end tests (Playwright): `python -m tests.support.admin_e2e report`.

Creates two fictional, onboarded app accounts in the TEST stack, has one report the other, and prints the
reported account's id and e-mail as JSON. Runs the app in-process with the same helpers as the integration
tests, and refuses to run against anything but the isolated test database and Redis.
"""

import asyncio
import json
import sys
import uuid

from httpx import ASGITransport, AsyncClient

from heloyu.core.config import get_settings
from tests.support.accounts import bearer
from tests.support.onboarding import onboarded
from tests.support.safety import guard_postgres


async def _report(category: str, details: str) -> dict[str, str]:
    from heloyu.main import create_app

    address = f"10.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"
    transport = ASGITransport(app=create_app(), client=(address, 40000))
    async with AsyncClient(transport=transport, base_url="http://test") as api:
        reporter = await onboarded(api)
        subject = await onboarded(api)
        response = await api.post(
            "/v1/reports",
            json={"user_id": subject["account"]["id"], "category": category, "details": details},
            headers=bearer(reporter),
        )
        if response.status_code != 201:
            raise SystemExit(f"report refused: {response.status_code} {response.text}")
        return {"subject_id": subject["account"]["id"], "subject_email": subject["email"]}


def main(argv: list[str]) -> int:
    settings = get_settings()
    guard_postgres(str(settings.database_url))
    if settings.environment != "test":
        raise SystemExit("admin_e2e runs only with ENVIRONMENT=test")
    if argv[1:2] == ["report"]:
        category = argv[2] if len(argv) > 2 else "threats"
        details = argv[3] if len(argv) > 3 else "End-to-end test report"
        print(json.dumps(asyncio.run(_report(category, details))))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
