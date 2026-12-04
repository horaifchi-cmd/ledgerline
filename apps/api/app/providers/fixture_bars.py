"""Deterministic synthetic OHLCV bars for the fixture build.

These bars exist so the chart, timeframe validation, and insufficient-history
states can be exercised before a licensed market-data feed is connected under
decision D1. They are generated from a stable symbol/timeframe seed, persist to
PostgreSQL, and are labelled synthetic everywhere. This module never calls a
vendor and must not be presented as market data.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from random import Random
from zoneinfo import ZoneInfo

from ..timeframes import REQUIRED_BARS
from .base import Bar

EXCHANGE_TZ = ZoneInfo("America/New_York")
FIXTURE_SOURCE = "fixture-synthetic"
FIXTURE_AS_OF = datetime(2026, 12, 3, 21, 0, tzinfo=timezone.utc)


@dataclass(frozen=True)
class BarSpec:
    step_minutes: int
    volatility: float
    slots: tuple[time, ...]


def _clock_slots(step: timedelta, count: int) -> tuple[time, ...]:
    base = datetime(2000, 1, 1, 9, 30)
    return tuple((base + step * index).time() for index in range(count))


SPECS: dict[str, BarSpec] = {
    "1D": BarSpec(1440, 0.0130, (time(16, 0),)),
    "4H": BarSpec(240, 0.0085, (time(10, 0), time(14, 0))),
    "1H": BarSpec(60, 0.0055, _clock_slots(timedelta(hours=1), 7)),
    "30m": BarSpec(30, 0.0038, _clock_slots(timedelta(minutes=30), 13)),
    "15m": BarSpec(15, 0.0028, _clock_slots(timedelta(minutes=15), 26)),
}


def _business_day_before(day: date) -> date:
    day -= timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def session_slots(timeframe: str, end: datetime, count: int) -> list[datetime]:
    """Return the most recent count complete session slots in UTC.

    Slots are built in exchange-local time, so the March and November DST
    transitions are handled by ZoneInfo rather than fixed UTC offsets.
    Weekends are skipped; exchange holidays are not simulated in fixture mode.
    """
    if timeframe not in SPECS:
        raise ValueError(f"unsupported timeframe {timeframe!r}")
    if end.tzinfo is None:
        raise ValueError("as-of timestamp must be timezone-aware")
    if count < 1:
        return []

    local_end = end.astimezone(EXCHANGE_TZ)
    spec = SPECS[timeframe]
    slots: list[datetime] = []
    day = local_end.date()
    while len(slots) < count:
        for clock in spec.slots:
            local = datetime.combine(day, clock, tzinfo=EXCHANGE_TZ)
            if local <= local_end:
                slots.append(local.astimezone(timezone.utc))
        if len(slots) >= count:
            break
        day = _business_day_before(day)
    slots.sort()
    return slots[-count:]


def generate_bars(
    symbol: str,
    timeframe: str,
    price: float,
    avg_volume: int,
    *,
    limit: int = 300,
    as_of: datetime = FIXTURE_AS_OF,
) -> list[Bar]:
    """Build a reproducible synthetic series whose final close equals price."""
    if price <= 0:
        raise ValueError("price must be positive")
    if avg_volume < 0:
        raise ValueError("volume must not be negative")
    if timeframe not in SPECS:
        raise ValueError(f"unsupported timeframe {timeframe!r}")
    spec = SPECS[timeframe]
    slots = session_slots(timeframe, as_of, limit)
    if not slots:
        return []

    seed = int.from_bytes(
        hashlib.sha256(f"ledgerline-fixture-v1:{symbol.upper()}:{timeframe}".encode()).digest()[:8],
        "big",
    )
    rng = Random(seed)
    legacy = int.from_bytes(hashlib.sha256(symbol.upper().encode()).digest()[:4], "big")
    reversal = ((legacy >> 5) & 1) == 1
    drift = (((legacy % 160) / 160) - 0.5) * spec.volatility * 0.11 * (-1 if reversal else 1)
    close = 100.0
    raw: list[tuple[float, float, float, float, int]] = []

    for index, _slot in enumerate(slots):
        phase = index / max(1, len(slots))
        trend = drift if index < len(slots) * 0.58 else drift * (2.2 if reversal else 0.35)
        cycle = math.sin(phase * math.pi * 3.2 + (legacy % 7)) * spec.volatility * 0.16
        shock = rng.gauss(0, 1) * spec.volatility
        open_price = close
        close = open_price * (1 + trend + cycle + shock)
        wick = abs(rng.gauss(0, 1)) * spec.volatility * 0.55
        high = max(open_price, close) * (1 + wick * 0.65)
        low = min(open_price, close) * (1 - wick * 0.65)
        bar_range = max(close / open_price - 1, -0.04)
        volume = avg_volume * min(1.0, spec.step_minutes / 390) * (
            0.55 + rng.random() * 0.9 + abs(bar_range) * 28
        )
        raw.append((open_price, high, low, close, max(0, int(round(volume)))))

    scale = price / raw[-1][3]
    return [
        Bar(
            ts=slot,
            open=round(open_price * scale, 2),
            high=round(high * scale, 2),
            low=round(low * scale, 2),
            close=round(close * scale, 2),
            volume=volume,
        )
        for slot, (open_price, high, low, close, volume) in zip(slots, raw, strict=True)
    ]


__all__ = [
    "BarSpec",
    "FIXTURE_AS_OF",
    "FIXTURE_SOURCE",
    "REQUIRED_BARS",
    "SPECS",
    "generate_bars",
    "session_slots",
]
