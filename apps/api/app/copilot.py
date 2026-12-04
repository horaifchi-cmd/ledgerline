"""Analysis-scoped, deterministic copilot.

The copilot never calls a model. Every answer is copied from the stored
deterministic sections, cites only evidence ids present in that analysis, and
declines questions that ask for advice, a forecast, or a general market view.
This is the safe baseline for the M5 copilot surface; an AI provider can be
added later behind the same evidence and numeric validation boundary.
"""

from __future__ import annotations

import re
from typing import Any

HTML = re.compile(r"<[^>]+>|javascript:|data:text/html", re.IGNORECASE)
ADVICE = re.compile(
    r"\b(?:should i|buy|sell|short|long|price target|target price|forecast|predict|guarantee|guaranteed|probability|chance)\b",
    re.IGNORECASE,
)

SECTION_BY_INTENT = {
    "summary": "summary",
    "trend": "trend",
    "structure": "structure",
    "levels": "levels",
    "momentum": "momentum",
    "volatility": "volatility",
    "volume": "volume",
    "alignment": "alignment",
    "scenarios": "scenarios",
    "risk": "limitations",
}

INTENT_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("summary", ("summar", "overview", "what does the report", "what is happening", "last price", "close")),
    ("scenarios", ("scenario", "invalidation", "trigger", "what would change", "if price")),
    ("levels", ("level", "support", "resistance")),
    ("volatility", ("volatil", "atr", "range")),
    ("momentum", ("momentum", "rsi", "macd")),
    ("volume", ("volume", "relative volume", "rvol")),
    ("alignment", ("alignment", "timeframe")),
    ("structure", ("structure", "pivot", "break", "trendline")),
    ("trend", ("trend", "ema", "direction", "regime")),
    ("risk", ("risk", "limitation", "uncertain", "missing", "weakness")),
)

SUPPORTED = (
    "the summary, trend, structure, levels, momentum, volatility, volume, "
    "multi-timeframe alignment, scenarios, or limitations"
)

def answer_analysis_question(report: dict[str, Any], question: str) -> dict[str, Any]:
    clean = " ".join(str(question).split())
    if not clean or HTML.search(clean):
        raise ValueError("question_invalid")
    lowered = clean.lower()
    if ADVICE.search(lowered):
        return _answer(
            "out_of_scope",
            "This copilot is scoped to the stored synthetic research report. It does not give "
            "advice, price targets, probabilities, forecasts, or execution instructions. "
            f"It can explain {SUPPORTED}.",
            [],
            report,
        )
    intent = _intent(lowered)
    if intent is None:
        return _answer(
            "out_of_scope",
            f"This copilot is scoped to this stored analysis. It can explain {SUPPORTED}. "
            "It does not answer general market questions or make recommendations.",
            [],
            report,
        )
    key = SECTION_BY_INTENT[intent]
    section = _section(report, key)
    if section is None or not str(section.get("body") or "").strip():
        return _answer(
            intent,
            "That section is not available in this stored analysis. The deterministic report "
            "does not fill missing evidence with prose.",
            [],
            report,
        )
    evidence_ids = _filter_evidence(report, section.get("evidenceIds") or [])
    return _answer(intent, str(section["body"]), evidence_ids, report)

def _intent(lowered: str) -> str | None:
    for intent, keywords in INTENT_KEYWORDS:
        if any(keyword in lowered for keyword in keywords):
            return intent
    return None

def _section(report: dict[str, Any], key: str) -> dict[str, Any] | None:
    for section in report.get("sections") or []:
        if isinstance(section, dict) and section.get("key") == key:
            return section
    return None

def _filter_evidence(report: dict[str, Any], ids: list[Any]) -> list[str]:
    known = {
        str(row.get("id"))
        for row in report.get("evidence") or []
        if isinstance(row, dict) and row.get("id")
    }
    return [str(item) for item in ids if str(item) in known]

def _answer(intent: str, text: str, evidence_ids: list[str], report: dict[str, Any]) -> dict[str, Any]:
    limitations = [str(item) for item in (report.get("limitations") or []) if str(item).strip()][:4]
    return {
        "intent": intent,
        "answer": text,
        "evidenceIds": evidence_ids,
        "limitations": limitations,
        "mode": "deterministic",
        "provider": "none",
        "disclaimer": (
            "Synthetic fixture bars, delayed and not licensed. This copilot is not investment "
            "advice and produces no target, probability, or order."
        ),
    }

__all__ = ["answer_analysis_question"]
