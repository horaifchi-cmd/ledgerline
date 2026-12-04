"""The one quote every screen shows, derived from the stored daily bars.

Price is the last daily close and the day change is measured against the close
before it, rounded as the analysis engine rounds it, so a daily report and the
watchlist cannot disagree. Market capitalisation cannot be derived from bars; it
stays reference data from the checked-in sample file, which also seeds the
synthetic bar generator.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from statistics import mean

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import MarketBar

FIXTURE_FILE = Path(__file__).resolve().parents[3] / "packages" / "fixtures" / "instruments.json"
AVERAGE_VOLUME_BARS = 20


@dataclass(frozen=True)
class ReferenceSnapshot:
    """Sample values: the generator's seed and non-price reference data."""

    price: float
    market_cap: float | None
    avg_volume: int


@dataclass(frozen=True)
class Quote:
    price: float
    previous_close: float
    change_pct: float
    avg_volume: int
    as_of: datetime
    source: str


@lru_cache(maxsize=1)
def _references() -> dict[str, ReferenceSnapshot]:
    with FIXTURE_FILE.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    out: dict[str, ReferenceSnapshot] = {}
    for raw in payload.get("instruments", []):
        try:
            out[str(raw["symbol"]).upper()] = ReferenceSnapshot(
                price=float(raw["price"]),
                market_cap=float(raw["marketCap"]) if raw.get("marketCap") is not None else None,
                avg_volume=int(raw["avgVolume"]),
            )
        except (KeyError, TypeError, ValueError):
            continue
    return out


def reference_for(symbol: str) -> ReferenceSnapshot | None:
    return _references().get(symbol.upper())


def latest_quotes(db: Session, instrument_ids: Iterable[int]) -> dict[int, Quote]:
    """Quotes for the instruments that have at least two stored daily bars."""

    ids = list(set(instrument_ids))
    if not ids:
        return {}
    rank = func.row_number().over(partition_by=MarketBar.instrument_id, order_by=MarketBar.ts.desc()).label("rank")
    recent = (
        select(MarketBar.instrument_id, MarketBar.ts, MarketBar.close, MarketBar.volume, MarketBar.source, rank)
        .where(MarketBar.instrument_id.in_(ids), MarketBar.timeframe == "1D")
        .subquery()
    )
    rows = db.execute(
        select(recent).where(recent.c.rank <= AVERAGE_VOLUME_BARS + 1).order_by(recent.c.instrument_id, recent.c.rank)
    ).all()
    series: dict[int, list] = {}
    for row in rows:
        series.setdefault(row.instrument_id, []).append(row)
    quotes: dict[int, Quote] = {}
    for instrument_id, bars in series.items():
        if len(bars) < 2 or bars[0].source != bars[1].source:
            continue
        last, previous = float(bars[0].close), float(bars[1].close)
        if previous <= 0:
            continue
        quotes[instrument_id] = Quote(
            price=round(last, 2),
            previous_close=round(previous, 2),
            change_pct=round((last - previous) / previous * 100, 2),
            avg_volume=int(mean(int(bar.volume) for bar in bars[1:])),
            as_of=bars[0].ts,
            source=bars[0].source,
        )
    return quotes
