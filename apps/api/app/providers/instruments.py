"""Checked-in reference universe.

This is symbol metadata only: symbol, legal name, listing venue, asset class,
sector and industry. It contains no prices and is not a market-data feed. The
file is read from disk once per process; reseed after editing it.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .base import SeedInstrument

ROOT = Path(__file__).resolve().parents[4]
REFERENCE_FILE = ROOT / "packages" / "fixtures" / "instruments.json"
ALLOWED_TYPES = {"Stock", "ETF"}


@lru_cache(maxsize=1)
def reference_universe() -> list[SeedInstrument]:
    with REFERENCE_FILE.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    out: list[SeedInstrument] = []
    for raw in payload.get("instruments", []):
        symbol = str(raw["symbol"]).upper()
        instrument_type = raw.get("type")
        if instrument_type not in ALLOWED_TYPES:
            raise ValueError(f"unsupported instrument type for {symbol!r}")
        out.append(
            SeedInstrument(
                symbol=symbol,
                name=str(raw["name"]),
                exchange=str(raw["exchange"]),
                type=instrument_type,
                sector=raw.get("sector"),
                industry=raw.get("industry"),
                currency=str(raw.get("currency", "USD")),
            )
        )
    symbols = [entry.symbol for entry in out]
    if len(symbols) != len(set(symbols)):
        raise ValueError("duplicate symbol in reference universe")
    return out
