"""Unit tests for deterministic fixture bars and exchange-time windows."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.providers.fixture_bars import generate_bars, session_slots
from app.timeframes import REQUIRED_BARS, TIMEFRAMES


def test_daily_slots_end_at_the_as_of_instant_across_dst() -> None:
    before_fall_back = datetime(2026, 10, 30, 20, 0, tzinfo=timezone.utc)
    assert session_slots("1D", before_fall_back, 1) == [before_fall_back]

    after_fall_back = datetime(2026, 11, 2, 21, 0, tzinfo=timezone.utc)
    assert session_slots("1D", after_fall_back, 1) == [after_fall_back]


def test_intraday_slots_follow_exchange_time_not_fixed_utc_offsets() -> None:
    fall_back_day = datetime(2026, 11, 2, 21, 0, tzinfo=timezone.utc)
    assert session_slots("1H", fall_back_day, 7) == [
        datetime(2026, 11, 2, hour, 30, tzinfo=timezone.utc)
        for hour in range(14, 21)
    ]

    spring_forward_day = datetime(2026, 3, 10, 20, 0, tzinfo=timezone.utc)
    assert session_slots("1H", spring_forward_day, 7) == [
        datetime(2026, 3, 10, hour, 30, tzinfo=timezone.utc)
        for hour in range(13, 20)
    ]


def test_slots_skip_weekends_and_respect_each_timeframe_grid() -> None:
    as_of = datetime(2026, 11, 2, 21, 0, tzinfo=timezone.utc)
    for timeframe in TIMEFRAMES:
        slots = session_slots(timeframe, as_of, 40)
        assert len(slots) == 40
        assert slots == sorted(slots)
        assert slots[-1] <= as_of
        for slot in slots:
            assert slot.weekday() < 5
    daily = session_slots("1D", as_of, 10)
    assert daily[-1] == as_of
    assert daily[-2].date().isoformat() == "2026-10-30"


def test_generated_bars_are_reproducible_and_respect_ohlcv_invariants() -> None:
    kwargs = {"limit": 120}
    first = generate_bars("AAPL", "15m", 231.4, 51_200_000, **kwargs)
    second = generate_bars("AAPL", "15m", 231.4, 51_200_000, **kwargs)
    other = generate_bars("MSFT", "15m", 478.2, 22_000_000, **kwargs)
    assert first == second
    assert first != other
    assert len(first) == 120
    assert first[-1].close == pytest.approx(231.4)
    assert other[-1].close == pytest.approx(478.2)
    assert all(bar.low <= min(bar.open, bar.close) for bar in first)
    assert all(bar.high >= max(bar.open, bar.close) for bar in first)
    assert all(bar.volume > 0 for bar in first)


def test_generated_windows_meet_or_expose_the_required_history() -> None:
    full = generate_bars("NVDA", "1D", 187.65, 210_000_000, limit=300)
    short = generate_bars("NVDA", "1D", 187.65, 210_000_000, limit=100)
    assert len(full) == 300
    assert len(short) == 100
    assert len(full) >= REQUIRED_BARS
    assert len(short) < REQUIRED_BARS


def test_invalid_timeframe_and_price_are_rejected() -> None:
    with pytest.raises(ValueError):
        generate_bars("AAPL", "5m", 100.0, 1_000_000)
    with pytest.raises(ValueError):
        generate_bars("AAPL", "1D", 0.0, 1_000_000)
    with pytest.raises(ValueError):
        session_slots("1D", datetime(2026, 12, 3, 21, 0), 5)
