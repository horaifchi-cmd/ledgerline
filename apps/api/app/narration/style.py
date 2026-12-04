"""Number style for narrative text. Exact values stay in the evidence index.

with_digits runs before validation, so a spelled-out number is checked like any
other. polished_narrative runs after it and only reformats accepted prose within
the tolerance the validator already allows.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
import re
from typing import Any

SUFFIXES = {"K": 10**3, "M": 10**6, "B": 10**9, "T": 10**12}

_UNITS = ("two", "three", "four", "five", "six", "seven", "eight", "nine")
_TEENS = ("ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen")
_TENS = ("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
_VALUES = {word: i + 2 for i, word in enumerate(_UNITS)} | {word: i + 10 for i, word in enumerate(_TEENS)}
_TENS_VALUES = {word: (i + 2) * 10 for i, word in enumerate(_TENS)}
_ONES = {"one": 1} | {word: i + 2 for i, word in enumerate(_UNITS)}
# "one" alone is left as a word: "one of the levels" is not a statistic.
_NUMBER_WORDS = re.compile(
    r"\b(?P<sign>(?:negative|minus)[ -])?(?:(?P<tens>" + "|".join(_TENS) + r")(?:[ -](?P<ones>one|" + "|".join(_UNITS)
    + r"))?|(?P<small>" + "|".join(_TEENS + _UNITS) + r")|(?P<single>(?<=negative )one|(?<=minus )one))\b",
    re.IGNORECASE,
)

# A decimal with three or more places that is not part of a version or date.
_LONG_DECIMAL = re.compile(r"(?<![\w.])(?<!\d:)((?:\d{1,3}(?:,\d{3})+|\d+)\.\d{3,})(?!\.?\d|Z\b)")
_LARGE = re.compile(r"(?<![\w.,])(\d{1,3}(?:,\d{3}){2,}|\d{7,})(\.\d+)?(?![\w]|[.,]\d)")
_SHORT_DECIMAL = re.compile(r"(?<![\w.])(\d+\.\d)(?![\w%]|\.\d)")
_PERCENT_WORD = re.compile(r"(\d(?:\.\d+)?)\s+percent\b(?!\s+of\b)", re.IGNORECASE)


def digits(text: str) -> str:
    def replace(match: re.Match[str]) -> str:
        if match["tens"]:
            value = _TENS_VALUES[match["tens"].lower()] + (_ONES[match["ones"].lower()] if match["ones"] else 0)
        else:
            value = 1 if match["single"] else _VALUES[match["small"].lower()]
        return f"{'-' if match['sign'] else ''}{value}"

    return _NUMBER_WORDS.sub(replace, text)


def compact(value: float) -> str:
    """248036159.5 -> 248M, 3480000000000 -> 3.48T. Three significant digits."""

    for suffix, size in reversed(SUFFIXES.items()):
        if abs(value) >= size:
            scaled = value / size
            places = 0 if abs(scaled) >= 100 else 1 if abs(scaled) >= 10 else 2
            return f"{scaled:.{places}f}{suffix}"
    return f"{value:g}"


def _two_places(raw: str) -> str:
    value = Decimal(raw.replace(",", "")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{value:,}" if "," in raw else str(value)


def _prices(report: dict[str, Any]) -> set[float]:
    facts = report.get("facts") or {}
    found = [(facts.get("price") or {}).get(key) for key in ("last", "prevClose", "high", "low")]
    found += [(facts.get("trend") or {}).get(key) for key in ("ema20", "ema50", "ema200")]
    found += [(facts.get("range") or {}).get(key) for key in ("high", "low")]
    found += [(facts.get("volatility") or {}).get("atr14")]
    found += [level.get("price") for level in facts.get("levels") or []]
    return {round(float(value), 2) for value in found if isinstance(value, (int, float))}


def polish(text: str, prices: set[float] = frozenset()) -> str:
    text = _LARGE.sub(lambda m: compact(float(m[1].replace(",", "") + (m[2] or ""))), text)
    text = _LONG_DECIMAL.sub(lambda m: _two_places(m[1]), text)
    text = _SHORT_DECIMAL.sub(lambda m: _two_places(m[1]) if float(m[1]) in prices else m[1], text)
    return _PERCENT_WORD.sub(r"\1%", text)


def _map(payload: dict[str, Any], change) -> dict[str, Any]:
    out = dict(payload)
    headline = payload.get("headline")
    if isinstance(headline, dict) and isinstance(headline.get("text"), str):
        out["headline"] = {**headline, "text": change(headline["text"])}
    if isinstance(payload.get("paragraphs"), list):
        out["paragraphs"] = [
            {**row, "text": change(row["text"])} if isinstance(row, dict) and isinstance(row.get("text"), str) else row
            for row in payload["paragraphs"]
        ]
    return out


def with_digits(payload: dict[str, Any]) -> dict[str, Any]:
    return _map(payload, digits)


def polished_narrative(payload: dict[str, Any], report: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    prices = _prices(report)
    out = _map(payload, lambda text: polish(text, prices))
    return out["headline"], out["paragraphs"]
