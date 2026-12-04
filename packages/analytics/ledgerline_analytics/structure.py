"""Swing pivots, sequence labels, and break-of-structure facts."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC
from typing import Any

from .config import CONFIG
from .types import Bar

def find_pivots(bars: Sequence[Bar], k: int = CONFIG.pivot_bars) -> list[dict[str, Any]]:
    """Return confirmed highs/lows only. A pivot at i needs k closed bars after it."""
    pivots: list[dict[str, Any]] = []
    if len(bars) < k * 2 + 1:
        return pivots
    for i in range(k, len(bars) - k):
        bar = bars[i]
        left = bars[i - k:i]
        right = bars[i + 1:i + k + 1]
        if all(bar.h > other.h for other in left) and all(bar.h > other.h for other in right):
            pivots.append(
                {
                    "index": i,
                    "confirmedIndex": i + k,
                    "type": "high",
                    "price": float(bar.h),
                    "t": bar.t.astimezone(UTC).isoformat(),
                }
            )
        if all(bar.l < other.l for other in left) and all(bar.l < other.l for other in right):
            pivots.append(
                {
                    "index": i,
                    "confirmedIndex": i + k,
                    "type": "low",
                    "price": float(bar.l),
                    "t": bar.t.astimezone(UTC).isoformat(),
                }
            )
    return sorted(pivots, key=lambda row: (int(row["index"]), str(row["type"])))

def classify_structure(pivots: Sequence[dict[str, Any]]) -> dict[str, Any]:
    highs = [p for p in pivots if p["type"] == "high"][-4:]
    lows = [p for p in pivots if p["type"] == "low"][-4:]
    recent = sorted([*highs[-2:], *lows[-2:]], key=lambda row: int(row["index"]))[-4:]
    if len(highs) < 2 or len(lows) < 2:
        return {
            "label": "Unresolved",
            "direction": 0,
            "note": "Fewer than two confirmed swing highs and lows in this window.",
            "pivots": recent,
        }

    higher_high = highs[-1]["price"] > highs[-2]["price"]
    higher_low = lows[-1]["price"] > lows[-2]["price"]
    if higher_high and higher_low:
        label, direction = "Higher highs, higher lows", 1
        note = "Both the last swing high and the last swing low advanced."
    elif not higher_high and not higher_low:
        label, direction = "Lower highs, lower lows", -1
        note = "Both the last swing high and the last swing low stepped down."
    elif higher_high and not higher_low:
        label, direction = "Expanding range", 0
        note = "Highs advanced while lows stepped back: range expansion, not a clean trend."
    else:
        label, direction = "Contracting range", 0
        note = "Highs stepped back while lows advanced: compression inside a narrowing range."
    return {"label": label, "direction": direction, "note": note, "pivots": recent}

def break_of_structure(
    bars: Sequence[Bar],
    pivots: Sequence[dict[str, Any]],
    atr_value: float | None,
) -> list[dict[str, Any]]:
    """Close-only breaks. Wicks are ignored, and a failed break is a distinct fact."""
    if atr_value is None or atr_value <= 0:
        return []
    threshold = CONFIG.level_break_atr * atr_value
    highs = [p for p in pivots if p["type"] == "high"]
    lows = [p for p in pivots if p["type"] == "low"]
    events: list[dict[str, Any]] = []
    for start in range(len(bars)):
        close = float(bars[start].c)
        prior_high = [p for p in highs if int(p["confirmedIndex"]) < start]
        prior_low = [p for p in lows if int(p["confirmedIndex"]) < start]
        if prior_high:
            pivot = prior_high[-1]
            level = float(pivot["price"])
            if close >= level + threshold:
                events.append(
                    {
                        "type": "break_up",
                        "index": start,
                        "pivotPrice": level,
                        "barClose": close,
                        "distanceAtr": round((close - level) / atr_value, 3),
                        "failed": _failed(bars, start, level, "up"),
                    }
                )
        if prior_low:
            pivot = prior_low[-1]
            level = float(pivot["price"])
            if close <= level - threshold:
                events.append(
                    {
                        "type": "break_down",
                        "index": start,
                        "pivotPrice": level,
                        "barClose": close,
                        "distanceAtr": round((level - close) / atr_value, 3),
                        "failed": _failed(bars, start, level, "down"),
                    }
                )
    return events[-6:]

def _failed(bars: Sequence[Bar], start: int, level: float, direction: str) -> bool:
    for i in range(start + 1, min(start + 4, len(bars))):
        close = float(bars[i].c)
        if direction == "up" and close < level:
            return True
        if direction == "down" and close > level:
            return True
    return False
