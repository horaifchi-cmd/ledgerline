"""Documented level candidates, ATR clustering, and the strength rubric."""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median
from typing import Any

from .config import CONFIG
from .types import Bar

def build_levels(
    bars: Sequence[Bar],
    timeframe: str,
    atr_value: float | None,
    ema20: float | None,
    ema50: float | None,
    pivots: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    if not bars or atr_value is None or atr_value <= 0:
        return []
    last = float(bars[-1].c)
    n = len(bars)
    closes = [float(bar.c) for bar in bars]
    volumes = [max(int(bar.v), 1) for bar in bars]
    median_volume = float(median(volumes[-21:-1])) if n >= 21 else float(median(volumes))
    candidates: list[dict[str, Any]] = []

    def add(price: float, source: str, formed_index: int) -> None:
        if price <= 0:
            return
        candidates.append(
            {
                "price": float(price),
                "source": source,
                "formedIndex": formed_index,
                "volume": volumes[min(max(formed_index, 0), n - 1)],
            }
        )

    for window in (20, 50):
        if n >= window:
            high = max(float(bar.h) for bar in bars[-window:])
            low = min(float(bar.l) for bar in bars[-window:])
            add(high, f"{window}-bar high", n - 1)
            add(low, f"{window}-bar low", n - 1)
    if n >= 2:
        add(float(bars[-2].h), "Prior bar high", n - 2)
        add(float(bars[-2].l), "Prior bar low", n - 2)
    if ema20 is not None:
        add(ema20, "EMA 20", n - 1)
    if ema50 is not None:
        add(ema50, "EMA 50", n - 1)
    highs = [p for p in pivots if p["type"] == "high"][-3:]
    lows = [p for p in pivots if p["type"] == "low"][-3:]
    for pivot in sorted([*highs, *lows], key=lambda row: int(row["index"])):
        add(float(pivot["price"]), f"Swing {pivot['type']}", int(pivot["index"]))

    if not candidates:
        return []

    candidates.sort(key=lambda row: row["price"])
    clusters: list[dict[str, Any]] = []
    for candidate in candidates:
        cluster = clusters[-1] if clusters else None
        if cluster and abs(candidate["price"] - cluster["prices"][0]) <= CONFIG.level_cluster_atr * atr_value:
            cluster["prices"].append(candidate["price"])
            cluster["sources"].add(candidate["source"])
            cluster["volumes"].append(candidate["volume"])
            cluster["formedIndex"] = max(cluster["formedIndex"], candidate["formedIndex"])
        else:
            clusters.append(
                {
                    "prices": [candidate["price"]],
                    "sources": {candidate["source"]},
                    "volumes": [candidate["volume"]],
                    "formedIndex": candidate["formedIndex"],
                }
            )

    levels: list[dict[str, Any]] = []
    for cluster in clusters:
        prices = cluster["prices"]
        volumes = cluster["volumes"]
        total_volume = sum(volumes)
        price = sum(p * v for p, v in zip(prices, volumes)) / total_volume
        touches = sum(
            1
            for bar in bars[-CONFIG.level_touch_window:]
            if float(bar.h) >= price - CONFIG.level_test_atr * atr_value
            and float(bar.l) <= price + CONFIG.level_test_atr * atr_value
        )
        sources = sorted(cluster["sources"])
        confluence = len(sources) >= 2
        recency = int(cluster["formedIndex"]) >= n - 1 - CONFIG.level_recent_bars
        reaction = touches >= 2
        volume = volumes[-1] >= 1.5 * median_volume
        strength = sum((confluence, recency, reaction, volume))
        levels.append(
            {
                "price": round(price, 4),
                "role": "Resistance" if price >= last else "Support",
                "sources": sources,
                "touches": touches,
                "strength": min(strength, 4),
                "label": _strength_label(min(strength, 4)),
                "distancePct": round((price - last) / last * 100, 2) if last else 0.0,
                "distanceAtr": round(abs(price - last) / atr_value, 2),
                "formedIndex": int(cluster["formedIndex"]),
            }
        )

    levels.sort(key=lambda row: (-row["strength"], row["distanceAtr"], -row["price"]))
    selected = sorted(levels[: CONFIG.level_max], key=lambda row: row["distanceAtr"])
    out: list[dict[str, Any]] = []
    for index, level in enumerate(selected, start=1):
        evidence_id = f"LVL-{timeframe}-{index:02d}"
        out.append({**level, "id": evidence_id, "evidenceId": evidence_id})
    return out

def _strength_label(score: int) -> str:
    if score >= 3:
        return "strong"
    if score == 2:
        return "moderate"
    return "weak"
