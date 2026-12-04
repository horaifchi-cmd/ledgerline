"""Synthetic quote snapshots used by the interface.

Prices do not live in PostgreSQL in M2. The instrument table owns reference
data; these snapshots exist only so the design can be evaluated with realistic
shapes. They are read from the checked-in fixture and labelled everywhere. When
a licensed provider is contracted, this module is replaced by the bars/quote
path in M3 and every consumer keeps the same response shape.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

FIXTURE_FILE = Path(__file__).resolve().parents[3] / "packages" / "fixtures" / "instruments.json"


@dataclass(frozen=True)
class QuoteSnapshot:
    price: float
    change_pct: float
    market_cap: float | None
    avg_volume: int


@lru_cache(maxsize=1)
def _snapshots() -> dict[str, QuoteSnapshot]:
    with FIXTURE_FILE.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    out: dict[str, QuoteSnapshot] = {}
    for raw in payload.get("instruments", []):
        try:
            out[str(raw["symbol"]).upper()] = QuoteSnapshot(
                price=float(raw["price"]),
                change_pct=float(raw["changePct"]),
                market_cap=float(raw["marketCap"]) if raw.get("marketCap") is not None else None,
                avg_volume=int(raw["avgVolume"]),
            )
        except (KeyError, TypeError, ValueError):
            continue
    return out


def quote_for(symbol: str) -> QuoteSnapshot | None:
    return _snapshots().get(symbol.upper())
