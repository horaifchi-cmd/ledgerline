"""Reader wording for text that stored reports and the engine still carry.

Stored versions are immutable and their hashes cover the original text, so the
change is made on the way out, never in the database.
"""

from __future__ import annotations

import re
from typing import Any

_PHRASES = (
    ("Input bars are synthetic fixtures, delayed, and not licensed market data.", "Prices are demo data, not live market data."),
    ("Regime is insufficient_evidence because 1D, 4H, and 1H history is incomplete.", "There isn't enough daily, 4H and 1H history to classify the regime."),
    ("Regime is insufficient_evidence; 1D, 4H, and 1H complete windows are required.", "There isn't enough daily, 4H and 1H history to classify the regime."),
)
_PATTERNS = (
    (re.compile(r"fixture-synthetic"), "demo data"),
    (re.compile(r"synthetic fixtures?( data)?", re.IGNORECASE), "demo data"),
    (re.compile(r"\bfixtures?\b", re.IGNORECASE), "demo data"),
    (re.compile(r"\bsynthetic\b", re.IGNORECASE), "demo"),
    (re.compile(r"\bdeterministic\s+", re.IGNORECASE), ""),
    (re.compile(r"insufficient_evidence"), "insufficient evidence"),
    (re.compile(r"insufficient_history"), "insufficient history"),
)
# Identifiers other code relies on.
_KEEP = {"id", "key", "evidenceIds", "inputHash", "outputHash", "methodVersion", "status", "kind", "code"}


def plain(text: str) -> str:
    for old, new in _PHRASES:
        text = text.replace(old, new)
    for pattern, new in _PATTERNS:
        text = pattern.sub(new, text)
    return text


def plain_values(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: item if key in _KEEP else plain_values(item) for key, item in value.items()}
    if isinstance(value, list):
        return [plain_values(item) for item in value]
    return plain(value) if isinstance(value, str) else value
