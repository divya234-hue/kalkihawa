"""Save the API's OpenAPI schema for the website, which generates its TypeScript types from it.

  .\\.venv\\Scripts\\python.exe scripts\\export_openapi.py
  cd frontend; npm run gen:api

No database is needed: the schema comes from the response models, not from data.
tests/test_api.py checks that the saved file still matches the API, so the types cannot silently drift.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kalkihawa.api.app import create_app  # noqa: E402
from kalkihawa.api.settings import Settings  # noqa: E402

OUT = ROOT / "frontend" / "src" / "api" / "openapi.json"


def current_schema() -> dict:
    # the URL is never used: building the schema does not connect to anything
    return create_app(Settings(database_url="postgresql://unused@127.0.0.1:1/unused")).openapi()


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(current_schema(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}")
