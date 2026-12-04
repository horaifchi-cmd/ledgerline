"""Indicator primitives with explicit warm-up periods.

All functions return one value per input so callers can align facts to bars.
None means "not enough closed history"; it is never filled forward.
"""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median

from .config import CONFIG
from .types import Bar

def sma(values: Sequence[float], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    if period <= 0 or len(values) < period:
        return out
    running = sum(values[:period])
    out[period - 1] = running / period
    for i in range(period, len(values)):
        running += values[i] - values[i - period]
        out[i] = running / period
    return out

def ema(values: Sequence[float], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    if period <= 0 or len(values) < period:
        return out
    seed = sum(values[:period]) / period
    out[period - 1] = seed
    k = 2 / (period + 1)
    previous = seed
    for i in range(period, len(values)):
        previous = values[i] * k + previous * (1 - k)
        out[i] = previous
    return out

def rsi(values: Sequence[float], period: int = CONFIG.rsi_period) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    if period <= 0 or len(values) <= period:
        return out
    gains = 0.0
    losses = 0.0
    for i in range(1, period + 1):
        delta = values[i] - values[i - 1]
        if delta >= 0:
            gains += delta
        else:
            losses -= delta
    avg_gain = gains / period
    avg_loss = losses / period
    out[period] = _rsi_value(avg_gain, avg_loss)
    for i in range(period + 1, len(values)):
        delta = values[i] - values[i - 1]
        avg_gain = (avg_gain * (period - 1) + max(delta, 0.0)) / period
        avg_loss = (avg_loss * (period - 1) + max(-delta, 0.0)) / period
        out[i] = _rsi_value(avg_gain, avg_loss)
    return out

def _rsi_value(avg_gain: float, avg_loss: float) -> float:
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    return 100 - 100 / (1 + avg_gain / avg_loss)

def true_ranges(bars: Sequence[Bar]) -> list[float]:
    out: list[float] = []
    for i, bar in enumerate(bars):
        if i == 0:
            out.append(bar.h - bar.l)
        else:
            prev = bars[i - 1].c
            out.append(max(bar.h - bar.l, abs(bar.h - prev), abs(bar.l - prev)))
    return out

def atr(bars: Sequence[Bar], period: int = CONFIG.atr_period) -> list[float | None]:
    out: list[float | None] = [None] * len(bars)
    if period <= 0 or len(bars) < period:
        return out
    trs = true_ranges(bars)
    previous = sum(trs[:period]) / period
    out[period - 1] = previous
    for i in range(period, len(bars)):
        previous = (previous * (period - 1) + trs[i]) / period
        out[i] = previous
    return out

def macd(
    values: Sequence[float],
    fast: int = CONFIG.macd_fast,
    slow: int = CONFIG.macd_slow,
    signal: int = CONFIG.macd_signal,
) -> tuple[list[float | None], list[float | None], list[float | None]]:
    fast_line = ema(values, fast)
    slow_line = ema(values, slow)
    line: list[float | None] = [
        None if f is None or s is None else f - s
        for f, s in zip(fast_line, slow_line)
    ]
    first = next((i for i, value in enumerate(line) if value is not None), None)
    signal_line: list[float | None] = [None] * len(values)
    if first is not None:
        contiguous = [float(value) for value in line[first:]]  # type: ignore[arg-type]
        signal_values = ema(contiguous, signal)
        for offset, value in enumerate(signal_values):
            signal_line[first + offset] = value
    histogram = [
        None if value is None or sig is None else value - sig
        for value, sig in zip(line, signal_line)
    ]
    return line, signal_line, histogram

def bars_since_histogram_cross(histogram: Sequence[float | None]) -> int | None:
    values = [(index, value) for index, value in enumerate(histogram) if value is not None]
    if len(values) < 2:
        return None
    last_index, last_value = values[-1]
    sign = 1 if last_value >= 0 else -1
    for index, value in reversed(values[:-1]):
        current = 1 if value >= 0 else -1
        if current != sign:
            return last_index - index
    return None

def percentile_rank(
    values: Sequence[float],
    value: float,
    window: int = CONFIG.atr_percentile_window,
    minimum: int = CONFIG.atr_percentile_min,
) -> int | None:
    sample = [float(v) for v in values[-window:]]
    if len(sample) < minimum:
        return None
    below = sum(1 for item in sample if item <= value)
    return round(below / len(sample) * 100)

def rolling_median(values: Sequence[float]) -> float | None:
    if not values:
        return None
    return float(median(values))
