"""Supported analysis timeframes and depths, mirroring the SQL check constraints."""

TIMEFRAMES = ("1D", "4H", "1H", "30m", "15m")
DEPTHS = ("basic", "deep", "advanced")

# Minimum history before a deterministic section may render. Below this the API
# returns an explicit insufficient_history status instead of a shortened window.
REQUIRED_BARS = 260

# Credits per run by depth. Single source for UI copy and later billing.
DEPTH_COST = {"basic": 1, "deep": 3, "advanced": 8}
