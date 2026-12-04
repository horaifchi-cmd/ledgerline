"""Plan limits, read from the one file the web app also reads.

Timeframes, depths, history window and copilot allowance come from here by plan
name. Credits, watchlist size, export and advanced depth are copied onto the
account's entitlement when it is created, so an individual account can differ.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PLANS_FILE = Path(__file__).resolve().parents[3] / "packages" / "plans" / "plans.json"


@dataclass(frozen=True)
class Plan:
    key: str
    name: str
    credits: int
    watchlist: int
    history_days: int
    timeframes: tuple[str, ...]
    depths: tuple[str, ...]
    ai_note: bool
    copilot_messages: int
    export: bool
    advanced_depth: bool

    @property
    def history_months(self) -> int:
        return max(1, round(self.history_days / 30.4))


@lru_cache(maxsize=1)
def _plans() -> dict[str, Plan]:
    raw = json.loads(PLANS_FILE.read_text(encoding="utf-8"))
    return {
        key: Plan(
            key=key,
            name=row["name"],
            credits=row["credits"],
            watchlist=row["watchlist"],
            history_days=row["historyDays"],
            timeframes=tuple(row["timeframes"]),
            depths=tuple(row["depths"]),
            ai_note=row["aiNote"],
            copilot_messages=row["copilotMessages"],
            export=row["export"],
            advanced_depth=row["advancedDepth"],
        )
        for key, row in raw.items()
    }


def plan_for(key: str) -> Plan:
    """An unknown plan gets the Free limits, never more."""

    return _plans().get(key) or _plans()["free"]
