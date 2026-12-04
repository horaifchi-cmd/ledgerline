"""M5 exit evidence: 50 seeded deterministic reports validate cleanly.

These are synthetic fixture analyses, not licensed data. The narrative payload is
composed from the deterministic sections themselves and is only used to prove the
validator accepts evidence-bound prose at corpus scale. It is not model output and
is not stored or rendered as an AI narrative.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ledgerline_analytics import Bar, analyze

from app.narration.validate import validate_narrative
from app.narration.schema import NARRATIVE_SCHEMA_VERSION

START = datetime(2026, 1, 2, 14, 30, tzinfo=UTC)
PARAGRAPH_KEYS = ("summary", "structure", "levels", "volatility")

def series(count: int = 300, *, base: float = 100.0) -> list[Bar]:
    bars: list[Bar] = []
    close = base
    for i in range(count):
        drift = 0.32 if i % 7 < 4 else -0.16
        open_ = close
        close = max(1.0, close + drift + ((i % 5) - 2) * 0.07)
        high = max(open_, close) + 0.42
        low = min(open_, close) - 0.38
        bars.append(
            Bar(
                t=START + timedelta(days=1) * i,
                o=round(open_, 6),
                h=round(high, 6),
                l=round(low, 6),
                c=round(close, 6),
                v=1_000_000 + (i % 17) * 75_000,
            )
        )
    return bars

def narrative_from_report(report: dict) -> dict:
    by_key = {section["key"]: section for section in report["sections"]}
    paragraphs = [
        {
            "kind": key,
            "text": by_key[key]["body"],
            "evidenceIds": list(by_key[key]["evidenceIds"][:6]),
        }
        for key in PARAGRAPH_KEYS
    ]
    summary = by_key["summary"]
    return {
        "schemaVersion": NARRATIVE_SCHEMA_VERSION,
        "headline": {
            "text": f"{report['symbol']} {report['timeframe']} evidence-bound research note",
            "evidenceIds": list(summary["evidenceIds"][:6]),
        },
        "paragraphs": paragraphs,
    }

def test_fifty_seeded_reports_pass_narrative_validation() -> None:
    accepted = 0
    for index in range(50):
        symbol = f"TST{index:02d}"
        report = analyze(symbol, "1D", "basic", {"1D": series(base=40.0 + index)}).payload
        payload = narrative_from_report(report)
        result = validate_narrative(payload, report)
        assert result.ok, (symbol, [vars(issue) for issue in result.issues])
        accepted += 1
    assert accepted == 50
