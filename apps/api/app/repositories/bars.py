"""Read persisted bars with a short in-process cache."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..cache import TTLCache
from ..models import MarketBar
from ..timeframes import REQUIRED_BARS

CACHE_TTL_SECONDS = 30.0
CACHE_SIZE = 128


class BarSeriesError(RuntimeError):
    """The stored series cannot be served without inventing data."""


@dataclass(frozen=True)
class BarPoint:
    t: datetime
    o: float
    h: float
    l: float
    c: float
    v: int


@dataclass(frozen=True)
class BarSeries:
    instrument_id: int
    timeframe: str
    bars: tuple[BarPoint, ...]
    source: str
    adjusted: bool
    ingested_at: datetime | None
    status: str
    cache_hit: bool = False

    @property
    def count(self) -> int:
        return len(self.bars)

    @property
    def as_of(self) -> datetime | None:
        return self.bars[-1].t if self.bars else None


_cache: TTLCache[tuple[int, str, int], BarSeries] = TTLCache(
    max_entries=CACHE_SIZE, ttl_seconds=CACHE_TTL_SECONDS
)


def invalidate() -> None:
    _cache.clear()


def load(db: Session, instrument_id: int, timeframe: str, limit: int = 300) -> BarSeries:
    key = (instrument_id, timeframe, limit)
    cached = _cache.get(key)
    if cached is not None:
        return replace(cached, cache_hit=True)

    rows = list(
        db.scalars(
            select(MarketBar)
            .where(
                MarketBar.instrument_id == instrument_id,
                MarketBar.timeframe == timeframe,
            )
            .order_by(MarketBar.ts.desc())
            .limit(limit)
        ).all()
    )
    rows.reverse()
    sources = {row.source for row in rows}
    adjusted = {bool(row.adjusted) for row in rows}
    if len(sources) > 1:
        raise BarSeriesError("mixed_provider")
    if len(adjusted) > 1:
        raise BarSeriesError("mixed_adjustment")

    points = tuple(
        BarPoint(
            t=row.ts,
            o=float(row.open),
            h=float(row.high),
            l=float(row.low),
            c=float(row.close),
            v=int(row.volume),
        )
        for row in rows
    )
    series = BarSeries(
        instrument_id=instrument_id,
        timeframe=timeframe,
        bars=points,
        source=next(iter(sources), ""),
        adjusted=next(iter(adjusted), False),
        ingested_at=max((row.ingested_at for row in rows), default=None),
        status="ok" if len(points) >= REQUIRED_BARS else "insufficient_history",
    )
    _cache.set(key, series)
    return series


__all__ = [
    "BarPoint",
    "BarSeries",
    "BarSeriesError",
    "invalidate",
    "load",
]
