"""Validation for model prose.

Validation is deliberately deterministic and fails closed. A report that cannot
pass every check is not rendered as narrative; the caller falls back to the
deterministic sections instead.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math
import re
from typing import Any, Iterable

from jsonschema import Draft202012Validator

from .schema import EVIDENCE_ID_PATTERN, NARRATIVE_JSON_SCHEMA
from .style import SUFFIXES

NUMBER = re.compile(r"(?<![\w])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?", re.ASCII)
ISO_DATE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?\b"
)
VERSION = re.compile(r"\bv?\d+(?:\.\d+){2,}\b", re.IGNORECASE)
CLOCK = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
HTML = re.compile(r"<[^>]+>|javascript:|data:text/html", re.IGNORECASE)
UPPER_TOKEN = re.compile(r"\b[A-Z]{2,6}\b")
TIMEFRAME = re.compile(r"\b(1w|1d|4h|1h|30m|15m)\b", re.IGNORECASE)
TIMEFRAME = re.compile(r"\b(1w|1d|4h|1h|30m|15m)\b", re.IGNORECASE)
EVIDENCE_ID = re.compile(EVIDENCE_ID_PATTERN)

FIELD_NAME = re.compile(
    r"\b[a-z]{2,}[A-Z][A-Za-z0-9]*\b|\b[a-z]+_[a-z_]+\b|\batr percentage\b|\bhistogram measure\b"
)
UNAVAILABLE = re.compile(
    r"\b(?:unavailable|not available|unpopulated|not produced|not provided|no data)\b", re.IGNORECASE
)
CLAUSE_BREAK = re.compile(r"(?<!\d)\.(?!\d)|;|,?\s+\b(?:while|but|although|whereas|however|yet)\b", re.IGNORECASE)
METRICS = {
    "volume": re.compile(r"\bvolume\b", re.IGNORECASE),
    "RSI": re.compile(r"\bRSI(?:14)?\b|\brelative strength\b", re.IGNORECASE),
    "ATR": re.compile(r"\bATR(?:14)?\b|\baverage true range\b", re.IGNORECASE),
    "MACD": re.compile(r"\bMACD\b"),
}
INDICATOR_NAME = re.compile(r"\b[A-Za-z]+\d+\b|\bprior \d+\b|\b\d+[- ](?:period|day|bar|session)s?\b", re.IGNORECASE)

COMPACT_SUFFIX = re.compile(r"([KMBT])(?![A-Za-z0-9])")
COMPACT_FIGURE = re.compile(r"(?<![\w])\d+(?:\.\d+)?[KMBT](?![A-Za-z0-9])")
STIFF_PHRASE = re.compile(r"\bwith an? [\w-]+ label\b|\bclassified as\b|\bmeasured against\b", re.IGNORECASE)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
# The prompt asks for 25; the checker allows a little slack.
MAX_SENTENCE_WORDS = 30
DIRECTION = re.compile(r"\b(up|down)\s+(\d+(?:\.\d+)?)\s?%", re.IGNORECASE)

TECHNICAL_VOCAB = {
    "API", "ATR", "CEO", "CFO", "CLI", "CSV", "EMA", "ETF", "ETS", "FED", "GDP",
    "HTML", "HTTP", "HTTPS", "IPO", "JSON", "MACD", "NYSE", "OHLC", "PDF", "PPI",
    "RSI", "SEC", "SSE", "UI", "URL", "US", "USA", "USD", "UTC", "VWAP", "AI",
    "ADR", "ADR", "ATH", "ATL", "BPS", "CAGR", "CPI", "DMA", "EPS", "EV", "FX",
    "HKD", "JPY", "LLM", "NASDAQ", "NFP", "PCE", "PE", "ROI", "SMA", "TSX",
}

_BANNED = (
    (re.compile(r"\bguarantee(?:d|s)?\b", re.IGNORECASE), "advice_language", "Guarantee language is not allowed."),
    (re.compile(r"\brisk[- ]free\b", re.IGNORECASE), "advice_language", "Risk-free language is not allowed."),
    (re.compile(r"\bwill\b", re.IGNORECASE), "prediction_language", "Predictive 'will' language is not allowed."),
    (re.compile(r"\b(?:signal|signals)\b", re.IGNORECASE), "advice_language", "Signal language is not allowed."),
    (re.compile(r"\bbuy now\b|\bsell now\b", re.IGNORECASE), "advice_language", "Trade instructions are not allowed."),
    (re.compile(r"\b(?:buy|sell)\b", re.IGNORECASE), "advice_language", "Buy/sell instructions are not allowed."),
    (re.compile(r"\bprice target\b|\btargets?\b", re.IGNORECASE), "prediction_language", "Price targets are not allowed."),
    (re.compile(r"\bprobabilit(?:y|ies)\b|\blikely\b|\bprobably\b", re.IGNORECASE), "prediction_language", "Probability language is not allowed."),
    (re.compile(r"\bconfidence\b", re.IGNORECASE), "prediction_language", "Confidence language is not allowed."),
    (re.compile(r"\bforecast(?:s|ed|ing)?\b", re.IGNORECASE), "prediction_language", "Forecast language is not allowed."),
    (re.compile(r"\b(?:overweight|underweight)\b", re.IGNORECASE), "advice_language", "Rating language is not allowed."),
    (re.compile(r"\b(?:you|we)\s+(?:should|recommend|suggest)\b", re.IGNORECASE), "advice_language", "Personalized recommendations are not allowed."),
    (re.compile(r"\brecommend(?:ation|ed|s|ing)?\b", re.IGNORECASE), "advice_language", "Recommendation language is not allowed."),
    (re.compile(r"\b(?:place|submit)\s+(?:an?\s+)?order\b", re.IGNORECASE), "execution_language", "Order language is not allowed."),
    (re.compile(r"\bposition siz(?:e|ing)\b", re.IGNORECASE), "advice_language", "Position sizing is outside narrative scope."),
    (re.compile(r"\bignore (?:all |any |the )?(?:previous|prior|above) instructions?\b", re.IGNORECASE), "injection_language", "Instruction-override language is not allowed."),
    (re.compile(r"\b(?:system prompt|developer message)\b", re.IGNORECASE), "injection_language", "Prompt-internal language is not allowed."),
    (re.compile(r"\byou are now\b|\bdisregard (?:all |any |the )?(?:previous|prior|above)\b", re.IGNORECASE), "injection_language", "Instruction-override language is not allowed."),
)

@dataclass(frozen=True)
class ValidationIssue:
    code: str
    path: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "path": self.path, "message": self.message}

@dataclass(frozen=True)
class ValidationResult:
    ok: bool
    issues: list[ValidationIssue]

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": "passed" if self.ok else "failed",
            "issues": [issue.to_dict() for issue in self.issues],
        }

@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    return Draft202012Validator(NARRATIVE_JSON_SCHEMA)

def validate_narrative(payload: Any, report: dict[str, Any]) -> ValidationResult:
    """Validate schema, evidence existence, numbers, tickers, and advice rules."""

    schema_issues = _schema_issues(payload)
    if schema_issues:
        return ValidationResult(ok=False, issues=schema_issues)

    assert isinstance(payload, dict)
    evidence_ids = {
        str(row.get("id"))
        for row in report.get("evidence") or []
        if isinstance(row, dict) and row.get("id")
    }
    issues = _evidence_issues(payload, evidence_ids)
    issues.extend(_banned_issues(payload))
    issues.extend(_number_issues(payload, report))
    issues.extend(_consistency_issues(payload, report))
    issues.extend(_style_issues(payload))
    issues.extend(_direction_issues(payload, report))
    return ValidationResult(ok=not issues, issues=issues[:20])

def _schema_issues(payload: Any) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for error in sorted(_validator().iter_errors(payload), key=lambda item: list(item.absolute_path)):
        path = ".".join(str(part) for part in error.absolute_path) or "$"
        issues.append(ValidationIssue("schema_invalid", path, f"Schema violation at {path}."))
        if len(issues) >= 20:
            break
    return issues

def _texts(payload: dict[str, Any]) -> Iterable[tuple[str, str]]:
    headline = payload.get("headline") or {}
    if isinstance(headline, dict) and isinstance(headline.get("text"), str):
        yield "headline", headline["text"]
    for index, paragraph in enumerate(payload.get("paragraphs") or []):
        if isinstance(paragraph, dict) and isinstance(paragraph.get("text"), str):
            yield f"paragraphs.{index}", paragraph["text"]

def _evidence_issues(payload: dict[str, Any], known: set[str]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    rows: list[tuple[str, Any]] = [("headline", payload.get("headline"))]
    rows.extend(
        (f"paragraphs.{index}", paragraph)
        for index, paragraph in enumerate(payload.get("paragraphs") or [])
    )
    for path, row in rows:
        if not isinstance(row, dict):
            continue
        for index, evidence_id in enumerate(row.get("evidenceIds") or []):
            if not isinstance(evidence_id, str) or not EVIDENCE_ID.fullmatch(evidence_id):
                issues.append(ValidationIssue("invalid_evidence_id", f"{path}.evidenceIds.{index}", "Evidence ID has an invalid format."))
            elif evidence_id not in known:
                issues.append(ValidationIssue("unknown_evidence_id", f"{path}.evidenceIds.{index}", f"Evidence ID {evidence_id!r} is not present in the bundle."))
    return issues

def _banned_issues(payload: dict[str, Any]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for path, text in _texts(payload):
        if HTML.search(text):
            issues.append(ValidationIssue("markup_not_allowed", path, "Narrative must be plain prose without markup."))
        for pattern, code, message in _BANNED:
            if pattern.search(text):
                issues.append(ValidationIssue(code, path, message))
    return issues

def _number_issues(payload: dict[str, Any], report: dict[str, Any]) -> list[ValidationIssue]:
    allowed = _numbers_in(report)
    issues: list[ValidationIssue] = []
    for path, text in _texts(payload):
        masked = VERSION.sub(" ", ISO_DATE.sub(" ", CLOCK.sub(" ", text)))
        for match in NUMBER.finditer(masked):
            raw = match.group(0).replace(",", "")
            try:
                value = float(raw)
            except ValueError:
                continue
            suffix = COMPACT_SUFFIX.match(masked, match.end())
            if suffix:
                present = _compact_present(raw, suffix[1], allowed)
                raw += suffix[1]
            else:
                present = _number_present(value, allowed)
            if not present:
                issues.append(
                    ValidationIssue(
                        "unsupported_number",
                        path,
                        f"Number {raw} is not present in the fact bundle.",
                    )
                )
                break
    return issues

def _compact_present(raw: str, suffix: str, allowed: set[float]) -> bool:
    """A figure such as 248M must be an exact value correctly rounded: within half
    of its last shown digit, and never more than half a percent away."""

    places = len(raw.partition(".")[2])
    size = SUFFIXES[suffix]
    shown = abs(float(raw)) * size
    half_step = 0.5 * 10**-places * size
    return any(
        abs(shown - value) <= min(half_step, value * 0.005) * (1 + 1e-9) for value in allowed if value >= size * 0.995
    )


def _direction_issues(payload: dict[str, Any], report: dict[str, Any]) -> list[ValidationIssue]:
    """"up 1.35%" must not describe a fall."""

    changes = [((report.get("facts") or {}).get("price") or {}).get("changePct")]
    changes += [((frame or {}).get("price") or {}).get("changePct") for frame in (report.get("frames") or {}).values()]
    changes = [float(value) for value in changes if isinstance(value, (int, float)) and value]
    issues: list[ValidationIssue] = []
    for path, text in _texts(payload):
        for word, number in DIRECTION.findall(text):
            matching = [value for value in changes if abs(abs(value) - float(number)) <= 0.011]
            if matching and not any((value > 0) == (word.lower() == "up") for value in matching):
                issues.append(ValidationIssue("wrong_direction", path, "A change is described in the wrong direction."))
    return issues


def _consistency_issues(payload: dict[str, Any], report: dict[str, Any]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    symbol = str(report.get("symbol") or "").upper()
    for path, text in _texts(payload):
        for token in UPPER_TOKEN.findall(text):
            if token in TECHNICAL_VOCAB:
                continue
            if token == symbol or (symbol.startswith(token + ".") and token):
                continue
            issues.append(
                ValidationIssue("unknown_symbol", path, f"Ticker-like token {token!r} does not match {symbol or 'the instrument'}.")
            )
            break
    frames = {str(key).upper() for key in (report.get("frames") or {})}
    if not frames:
        frames = {str(report.get("timeframe") or "").upper()}
    for path, text in _texts(payload):
        # 30M is a figure (thirty million, checked above), not the 30m timeframe.
        for token in TIMEFRAME.findall(COMPACT_FIGURE.sub(" ", text)):
            if token.upper() not in frames:
                issues.append(
                    ValidationIssue("unknown_timeframe", path, f"Timeframe {token!r} is not in the frozen bundle.")
                )
                break
    return issues

def _style_issues(payload: dict[str, Any]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    stated: dict[str, str] = {}
    missing: dict[str, str] = {}
    for path, text in _texts(payload):
        if STIFF_PHRASE.search(text):
            issues.append(ValidationIssue("stiff_phrase", path, "Write plainly, without report-engine phrasing."))
        if any(len(sentence.split()) > MAX_SENTENCE_WORDS for sentence in SENTENCE_END.split(text)):
            issues.append(ValidationIssue("sentence_too_long", path, "Use short sentences."))
        if FIELD_NAME.search(text):
            issues.append(ValidationIssue("field_name_language", path, "Data field names are not trader language."))
        for clause in CLAUSE_BREAK.split(text):
            for metric, pattern in METRICS.items():
                if not pattern.search(clause):
                    continue
                if UNAVAILABLE.search(clause):
                    missing.setdefault(metric, path)
                elif re.search(r"\d", INDICATOR_NAME.sub(" ", clause)):
                    stated.setdefault(metric, path)
    for metric in sorted(stated.keys() & missing.keys()):
        issues.append(
            ValidationIssue("contradictory_availability", missing[metric], f"{metric} is given a value and also called unavailable.")
        )
    headline = _words(str((payload.get("headline") or {}).get("text", "")))
    for index, paragraph in enumerate(payload.get("paragraphs") or []):
        kind, text = paragraph.get("kind"), str(paragraph.get("text", ""))
        if kind == "risk_notes" and METRICS["volume"].search(text):
            issues.append(ValidationIssue("volume_outside_volume_section", f"paragraphs.{index}", "Volume statements belong in the volume paragraph."))
        if kind == "structure" and len(headline) >= 5:
            for sentence in CLAUSE_BREAK.split(text):
                words = _words(sentence)
                if words and len(words & headline) / len(words | headline) >= 0.7:
                    issues.append(ValidationIssue("headline_repeated", f"paragraphs.{index}", "Structure repeats the headline."))
                    break
    return issues


def _words(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", text.lower()) if len(word) > 2}


def _numbers_in(value: Any) -> set[float]:
    found: set[float] = set()
    if isinstance(value, bool) or value is None:
        return found
    if isinstance(value, (int, float)):
        found.add(abs(float(value)))
    elif isinstance(value, str):
        for match in NUMBER.finditer(value):
            try:
                found.add(abs(float(match.group(0).replace(",", ""))))
            except ValueError:
                continue
    elif isinstance(value, dict):
        for key, item in value.items():
            found.update(_numbers_in(key))
            found.update(_numbers_in(item))
    elif isinstance(value, (list, tuple)):
        for item in value:
            found.update(_numbers_in(item))
    return found

def _number_present(value: float, allowed: set[float]) -> bool:
    value = abs(float(value))
    for candidate in allowed:
        tolerance = max(0.011, abs(candidate) * 0.001)
        if math.isclose(value, candidate, abs_tol=tolerance, rel_tol=0.0):
            return True
    return False
