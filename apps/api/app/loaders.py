"""Read the checked-in fixture snapshot metadata.

Only presentation facts (snapshot time and its label) come from the fixture
file now that instruments live in PostgreSQL. Prices never leave the web layer.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

FIXTURE_FILE = Path(__file__).resolve().parents[3] / "packages" / "fixtures" / "instruments.json"


@lru_cache(maxsize=1)
def fixture_as_of() -> str:
    with FIXTURE_FILE.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    return str(payload.get("asOf", ""))
