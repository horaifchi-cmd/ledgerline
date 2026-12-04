"""Published engine parameters.

Any change here changes methodVersion and requires a changelog entry and a
golden-test update. The values are descriptive, not optimized.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json

ENGINE_VERSION = "1.0.1"
METHODOLOGY_VERSION = "1.0"
REPORT_SCHEMA_VERSION = "1.0"

TF_LABELS = {
    "1D": "Daily",
    "4H": "4 hours",
    "1H": "1 hour",
    "30m": "30 min",
    "15m": "15 min",
}
TIMEFRAMES = tuple(TF_LABELS)
REQUIRED_BARS = 260
EXCHANGE_TZ = "America/New_York"

@dataclass(frozen=True)
class EngineConfig:
    sma_periods: tuple[int, ...] = (20, 50, 200)
    ema_periods: tuple[int, ...] = (20, 50)
    rsi_period: int = 14
    atr_period: int = 14
    macd_fast: int = 12
    macd_slow: int = 26
    macd_signal: int = 9
    slope_bars: int = 5
    slope_rising: float = 0.10
    slope_falling: float = -0.10
    rsi_overbought: float = 70.0
    rsi_oversold: float = 30.0
    pivot_bars: int = 3
    level_cluster_atr: float = 0.35
    level_test_atr: float = 0.20
    level_break_atr: float = 0.25
    level_max: int = 12
    level_recent_bars: int = 20
    level_touch_window: int = 60
    relative_volume_window: int = 20
    relative_volume_min_buckets: int = 15
    atr_percentile_window: int = 252
    atr_percentile_min: int = 120
    range_min_bars: int = 200
    evidence_recent_sessions: int = 1

CONFIG = EngineConfig()

def config_fingerprint() -> str:
    payload = {
        "engineVersion": ENGINE_VERSION,
        "methodologyVersion": METHODOLOGY_VERSION,
        "config": asdict(CONFIG),
        "requiredBars": REQUIRED_BARS,
    }
    return sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()

METHOD_VERSION = f"{METHODOLOGY_VERSION}+{config_fingerprint()[:12]}"

def timeframe_label(timeframe: str) -> str:
    return TF_LABELS.get(timeframe, timeframe)
