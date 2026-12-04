"""Rule-based regime votes and multi-timeframe alignment."""

from __future__ import annotations

from typing import Any

from .config import CONFIG

REQUIRED_REGIME_FRAMES = ("1D", "4H", "1H")

def classify_regime(facts: dict[str, dict[str, Any]]) -> dict[str, Any]:
    missing = [tf for tf in REQUIRED_REGIME_FRAMES if tf not in facts or facts[tf].get("count", 0) < 260]
    if missing:
        return {
            "status": "insufficient_evidence",
            "label": "insufficient_evidence",
            "score": 0,
            "agreement": 0,
            "votes": [],
            "checks": [],
            "passed": [],
            "missing": missing,
            "note": "The 1D, 4H, and 1H windows must all be complete before a regime is labelled.",
        }

    votes: list[dict[str, Any]] = []
    for tf in REQUIRED_REGIME_FRAMES:
        row = facts[tf]
        close = float(row["price"]["last"])
        ema50 = float(row["trend"]["ema50"])
        slope = float(row["trend"]["ema50SlopeAtr"])
        vote = 1 if close > ema50 and slope > CONFIG.slope_rising else -1 if close < ema50 and slope < CONFIG.slope_falling else 0
        votes.append(
            {
                "timeframe": tf,
                "vote": vote,
                "close": round(close, 4),
                "ema50": round(ema50, 4),
                "slopeAtr": round(slope, 4),
                "closeAboveEma50": close > ema50,
            }
        )

    total = sum(int(vote["vote"]) for vote in votes)
    sign = 1 if total > 0 else -1 if total < 0 else 0
    agreement = sum(1 for vote in votes if sign != 0 and int(vote["vote"]) == sign)
    daily_percentile = facts["1D"]["volatility"]["atrPercentile"]

    if total >= 2 and agreement >= 2:
        label = "uptrend"
    elif total <= -2 and agreement >= 2:
        label = "downtrend"
    elif abs(total) <= 1 and daily_percentile is not None and int(daily_percentile) < 80:
        label = "range"
    else:
        label = "transition"

    return {
        "status": "ok",
        "label": label,
        "score": total,
        "agreement": agreement,
        "votes": votes,
        "checks": [f"{row['timeframe']} trend vote {'+' if row['vote'] > 0 else ''}{row['vote']}" for row in votes],
        "passed": [bool(row["vote"]) for row in votes],
        "missing": [],
        "note": f"Sum {total:+d}, {agreement} of 3 timeframes agree with the sign of the sum.",
    }

def _structure_direction(facts: dict[str, Any] | None) -> int | None:
    if not facts or facts.get("count", 0) < 260:
        return None
    return int(facts["structure"]["direction"])

def _ema_side(facts: dict[str, Any]) -> int:
    close = float(facts["price"]["last"])
    ema50 = float(facts["trend"]["ema50"])
    return 1 if close > ema50 else -1 if close < ema50 else 0

def alignment_matrix(facts: dict[str, dict[str, Any]]) -> dict[str, Any]:
    frames = REQUIRED_REGIME_FRAMES
    matrix: list[dict[str, Any]] = []
    unknown = False
    for base in frames:
        cells: list[dict[str, Any]] = []
        for peer in frames:
            base_facts = facts.get(base)
            peer_facts = facts.get(peer)
            base_dir = _structure_direction(base_facts)
            peer_dir = _structure_direction(peer_facts)
            if base == peer:
                cells.append({"base": base, "peer": peer, "status": "aligned", "structure": None})
                continue
            if base_dir is None or peer_dir is None or base_dir == 0 or peer_dir == 0:
                status = "unknown"
                unknown = True
            elif base_dir == peer_dir:
                status = "aligned"
            else:
                status = "conflicting"
            cells.append(
                {
                    "base": base,
                    "peer": peer,
                    "status": status,
                    "structure": {"base": base_dir, "peer": peer_dir},
                }
            )
        matrix.append({"timeframe": base, "cells": cells})

    one_d = facts.get("1D")
    four_h = facts.get("4H")
    one_h = facts.get("1H")
    if unknown:
        summary = "unknown"
    else:
        d1 = _structure_direction(one_d)
        d4 = _structure_direction(four_h)
        d1h = _structure_direction(one_h)
        if d1 == 1 and d4 == 1 and d1h is not None and d1h >= 0:
            summary = "aligned_up"
        elif d1 == -1 and d4 == -1 and d1h is not None and d1h <= 0:
            summary = "aligned_down"
        else:
            summary = "mixed"

    return {
        "status": "unknown" if unknown else "ok",
        "summary": summary,
        "frames": list(frames),
        "matrix": matrix,
        "note": "Agreement is based on confirmed structure direction and the EMA 50 side. Conflicts are not averaged.",
    }
