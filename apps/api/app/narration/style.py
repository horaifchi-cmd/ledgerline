"""Presentation of narrative text. Exact values stay in the evidence index."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
import re
from typing import Any

# A decimal with three or more places that is not part of a version or date.
_LONG_DECIMAL = re.compile(r"(?<![\w.])(?<!\d:)((?:\d{1,3}(?:,\d{3})+|\d+)\.\d{3,})(?!\.?\d|Z\b)")


def round_prose(text: str) -> str:
    def two_places(match: re.Match[str]) -> str:
        raw = match.group(1)
        value = Decimal(raw.replace(",", "")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return f"{value:,}" if "," in raw else str(value)

    return _LONG_DECIMAL.sub(two_places, text)


def rounded_narrative(payload: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    headline = {**payload["headline"], "text": round_prose(payload["headline"]["text"])}
    paragraphs = [{**row, "text": round_prose(row["text"])} for row in payload["paragraphs"]]
    return headline, paragraphs
