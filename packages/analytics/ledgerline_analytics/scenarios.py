"""Rule-template scenarios from the frozen fact bundle.

No target prices, probabilities, time estimates, or advice. Every scenario names
the observation that would revise the view.
"""

from __future__ import annotations

from typing import Any

def build_scenarios(
    timeframe: str,
    last: float,
    levels: list[dict[str, Any]],
    regime: dict[str, Any],
    atr_value: float | None,
    ema20: float | None,
    volume_threshold: float,
) -> list[dict[str, Any]]:
    if not levels or atr_value is None or atr_value <= 0 or ema20 is None:
        return []
    supports = [level for level in levels if level["role"] == "Support"]
    resistances = [level for level in levels if level["role"] == "Resistance"]
    support = max(supports, key=lambda row: row["price"], default=None)
    resistance = min(resistances, key=lambda row: row["price"], default=None)
    if support is None or resistance is None:
        return []

    support_id = str(support["id"])
    resistance_id = str(resistance["id"])
    ema_id = f"EMA20-{timeframe}"
    volume_id = f"VOL20-{timeframe}"
    atr_id = f"ATR14-{timeframe}"
    # Cited only when a regime was actually classified.
    regime_ids = ["REGIME"] if regime.get("status") == "ok" else []
    bias = "constructive" if regime.get("label") == "uptrend" else "cautious" if regime.get("label") == "downtrend" else "neutral"
    s = float(support["price"])
    r = float(resistance["price"])
    e = float(ema20)

    return [
        {
            "id": "SCN-01",
            "direction": "up",
            "bias": "Constructive" if bias == "constructive" else "Neutral",
            "title": "Continuation above resistance",
            "trigger": f"A close above {r:.2f} on relative volume at or above {volume_threshold:.1f}x.",
            "confirmation": f"The next close holds above {r:.2f} and above the 20-period mean at {e:.2f}.",
            "invalidation": f"A close back below {r:.2f}, or below support at {s:.2f}, whichever comes first.",
            "evidenceIds": [resistance_id, ema_id, volume_id, *regime_ids],
            "whatWouldChange": f"A close back inside the range below {r:.2f} without a volume expansion.",
        },
        {
            "id": "SCN-02",
            "direction": "down",
            "bias": "Cautious" if bias == "cautious" else "Neutral",
            "title": "Breakdown through support",
            "trigger": f"A close below {s:.2f} on relative volume at or above {volume_threshold:.1f}x.",
            "confirmation": f"A retest of {s:.2f} from below fails to close back above it.",
            "invalidation": f"A close back above {s:.2f} and then above the 20-period mean at {e:.2f}.",
            "evidenceIds": [support_id, ema_id, volume_id, atr_id],
            "whatWouldChange": f"A close back above {s:.2f} on above-median volume.",
        },
        {
            "id": "SCN-03",
            "direction": "neutral",
            "bias": "Neutral",
            "title": "Range remains intact",
            "trigger": f"Price stays between support at {s:.2f} and resistance at {r:.2f}.",
            "confirmation": "Neither boundary closes with the required ATR separation.",
            "invalidation": f"A close outside {s:.2f} - {r:.2f} by at least 0.25 ATR.",
            "evidenceIds": [support_id, resistance_id, atr_id, *regime_ids],
            "whatWouldChange": f"A confirmed close beyond {s:.2f} or {r:.2f} that holds on the next bar.",
        },
    ]
