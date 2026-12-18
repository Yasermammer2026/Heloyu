"""Write the API's OpenAPI document for the TypeScript client: `python -m tests.support.openapi`."""

import json

from heloyu.main import create_app
from tests.unit.test_openapi_contract import SNAPSHOT

if __name__ == "__main__":
    SNAPSHOT.write_text(
        json.dumps(create_app().openapi(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Wrote {SNAPSHOT}")
