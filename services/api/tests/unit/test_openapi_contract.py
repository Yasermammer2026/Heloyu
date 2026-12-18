"""The API's OpenAPI document must match the snapshot the TypeScript client is tested against.

On an intended API change, run `make openapi` and update packages/api-client to match.
"""

import json
from pathlib import Path

from heloyu.main import create_app

SNAPSHOT = Path(__file__).resolve().parents[4] / "packages" / "api-client" / "openapi.json"


def test_openapi_matches_client_snapshot() -> None:
    assert SNAPSHOT.exists(), "missing snapshot: run `make openapi`"
    assert create_app().openapi() == json.loads(SNAPSHOT.read_text(encoding="utf-8")), (
        "API contract changed: run `make openapi` and update packages/api-client"
    )
