"""Independent tests for the deterministic analytics contract."""

from __future__ import annotations

from ledgerline_analytics import Bar, analyze

from datetime import datetime, timedelta, timezone

from datetime import UTC, datetime, timedelta

import pytest

from ledgerline_analytics import AnalysisError, Bar, analyze, build_preview
from ledgerline_analytics.engine import compute_frame, normalize_bars
from ledgerline_analytics.indicators import atr, ema, percentile_rank, rsi, sma
from ledgerline_analytics.levels import build_levels
from ledgerline_analytics.regime import alignment_matrix, classify_regime
from ledgerline_analytics.structure import classify_structure, find_pivots

START = datetime(2026, 1, 2, 14, 30, tzinfo=UTC)

def series(count: int = 300, *, step: timedelta = timedelta(days=1), base: float = 100.0) -> list[Bar]:
    bars: list[Bar] = []
    close = base
    for i in range(count):
        drift = 0.35 if i % 7 < 4 else -0.18
        open_ = close
        close = max(1.0, close + drift + ((i % 5) - 2) * 0.08)
        high = max(open_, close) + 0.45
        low = min(open_, close) - 0.40
        bars.append(
            Bar(
                t=START + step * i,
                o=round(open_, 6),
                h=round(high, 6),
                l=round(low, 6),
                c=round(close, 6),
                v=1_000_000 + (i % 17) * 75_000,
            )
        )
    return bars

def frame_facts(label: str, last: float, ema50: float, slope: float, atr_pct: int) -> dict:
    return {
        "count": 300,
        "price": {"last": last},
        "trend": {"ema50": ema50, "ema50SlopeAtr": slope},
        "volatility": {"atrPercentile": atr_pct},
        "structure": {"direction": 1 if last > ema50 else -1},
    }

def test_sma_ema_rsi_and_atr_match_independent_values() -> None:
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert sma(values, 3) == [None, None, 2.0, 3.0, 4.0]
    assert ema(values, 3) == pytest.approx([None, None, 2.0, 3.0, 4.0])
    assert rsi([1.0, 2.0, 3.0, 4.0, 5.0], 2)[-1] == 100.0
    assert rsi([5.0] * 20, 14)[-1] == 50.0
    bars = series(4, step=timedelta(hours=1), base=10.0)
    values = atr(bars, 3)
    assert values[2] is not None

def test_percentile_requires_a_documented_sample() -> None:
    assert percentile_rank([1.0] * 119, 1.0) is None
    sample = [float(i) for i in range(120)]
    assert percentile_rank(sample, 119.0) == 100
    assert percentile_rank(sample, 59.0) == 50

def test_pivots_are_confirmed_only_after_three_closed_bars_each_side() -> None:
    bars = series(20, step=timedelta(hours=1))
    bars[10] = Bar(t=bars[10].t, o=100, h=200, l=99, c=150, v=1_000)
    pivots = find_pivots(bars, 3)
    assert any(p["type"] == "high" and p["index"] == 10 for p in pivots)
    assert all(int(p["confirmedIndex"]) <= len(bars) - 1 for p in pivots)

    truncated = bars[:11]
    assert find_pivots(truncated, 3) == []

def test_structure_sequence_labels() -> None:
    def pivot(index: int, kind: str, price: float) -> dict:
        return {"index": index, "confirmedIndex": index + 3, "type": kind, "price": price, "t": "2026-01-01T00:00:00+00:00"}

    up = classify_structure([pivot(1, "low", 10), pivot(2, "high", 20), pivot(5, "low", 12), pivot(6, "high", 22)])
    assert up["label"] == "Higher highs, higher lows"
    assert up["direction"] == 1
    down = classify_structure([pivot(1, "low", 12), pivot(2, "high", 22), pivot(5, "low", 10), pivot(6, "high", 20)])
    assert down["label"] == "Lower highs, lower lows"
    assert down["direction"] == -1
    assert classify_structure([pivot(1, "low", 10)])["label"] == "Unresolved"

def test_regime_votes_and_alignment_are_explicit() -> None:
    facts = {
        "1D": frame_facts("1D", 120, 100, 0.4, 50),
        "4H": frame_facts("4H", 118, 100, 0.3, 70),
        "1H": frame_facts("1H", 116, 100, 0.2, 30),
    }
    regime = classify_regime(facts)
    assert regime["status"] == "ok"
    assert regime["score"] == 3
    assert regime["agreement"] == 3
    assert regime["label"] == "uptrend"
    matrix = alignment_matrix(facts)
    assert matrix["summary"] == "aligned_up"
    assert len(matrix["matrix"]) == 3

    missing = classify_regime({"1D": facts["1D"]})
    assert missing["status"] == "insufficient_evidence"
    assert missing["label"] == "insufficient_evidence"

def test_analysis_is_reproducible_and_evidence_is_closed() -> None:
    bars = series(300)
    first = analyze("AAPL", "1D", "deep", {"1D": bars})
    second = analyze("AAPL", "1D", "deep", {"1D": bars})
    assert first.payload["status"] == "ok"
    assert first.output_hash == second.output_hash
    assert first.payload["inputHash"] == second.payload["inputHash"]
    evidence_ids = {row["id"] for row in first.payload["evidence"]}
    for section in first.payload["sections"]:
        assert set(section["evidenceIds"]) <= evidence_ids
    for scenario in first.payload["scenarios"]:
        assert set(scenario["evidenceIds"]) <= evidence_ids
        assert scenario["direction"] in {"up", "down", "neutral"}
        assert "target" not in scenario["trigger"].lower()
        assert "probability" not in str(scenario).lower()

    changed = series(300)
    last = changed[-1]
    changed[-1] = Bar(t=last.t, o=last.o, h=last.h + 1, l=last.l, c=last.c + 1, v=last.v)
    third = analyze("AAPL", "1D", "deep", {"1D": changed})
    assert third.output_hash != first.output_hash

def test_short_history_returns_insufficient_without_substitution() -> None:
    bars = series(259)
    report = analyze("AAPL", "1D", "deep", {"1D": bars})
    assert report.payload["status"] == "insufficient_history"
    assert "259 of the 260" in report.payload["limitations"][0]
    assert report.payload["facts"] is None
    assert report.payload["scenarios"] == []

def test_normalization_rejects_mixed_sources_mixed_adjustments_and_bad_prices() -> None:
    bars = series(3)
    with pytest.raises(AnalysisError, match="mix providers"):
        normalize_bars([bars[0], Bar(**{**bars[1].__dict__, "source": "other"}), bars[2]], "1D")
    with pytest.raises(AnalysisError, match="mix adjustment"):
        normalize_bars([bars[0], Bar(**{**bars[1].__dict__, "adjusted": False}), bars[2]], "1D")
    with pytest.raises(AnalysisError, match="positive"):
        normalize_bars([Bar(t=START, o=0, h=1, l=0, c=1, v=1)], "1D")
    with pytest.raises(AnalysisError, match="timezone-aware"):
        normalize_bars([Bar(t=datetime(2026, 1, 2), o=1, h=2, l=0.5, c=1, v=1)], "1D")
    with pytest.raises(AnalysisError, match="share one timestamp"):
        normalize_bars([bars[0], Bar(**{**bars[0].__dict__, "h": bars[0].h + 1, "c": bars[0].c + 1})], "1D")

def test_duplicate_identical_bar_is_deduplicated() -> None:
    bars = series(3)
    normalized = normalize_bars([bars[0], bars[0], bars[1], bars[2]], "1D")
    assert len(normalized) == 3

def test_intraday_relative_volume_reports_insufficient_buckets() -> None:
    bars = series(300, step=timedelta(minutes=15))
    facts = compute_frame("15m", bars)
    assert facts["volume"]["status"] == "insufficient_history"
    assert facts["volume"]["relative"] is None
    assert facts["volume"]["required"] == 15

def test_level_strength_is_bounded_and_source_based() -> None:
    bars = series(300)
    facts = compute_frame("1D", bars)
    levels = build_levels(
        bars,
        "1D",
        facts["volatility"]["atr14"],
        facts["trend"]["ema20"],
        facts["trend"]["ema50"],
        find_pivots(bars),
    )
    assert levels
    assert len(levels) <= 12
    assert all(0 <= level["strength"] <= 4 for level in levels)
    assert all(level["sources"] for level in levels)
    assert all(level["id"].startswith("LVL-1D-") for level in levels)

def test_preview_and_stored_engine_share_the_contract() -> None:
    bars = series(300)
    preview = build_preview("MSFT", "1D", "basic", {"1D": bars})
    assert preview.payload["engineVersion"] == "1.0.1"
    assert preview.payload["schemaVersion"] == "1.0"
    assert preview.payload["outputHash"] == preview.output_hash


@pytest.mark.parametrize("timeframe", ["1D", "4H", "1H", "30m", "15m"])
@pytest.mark.parametrize("depth", ["basic", "deep", "advanced"])
def test_every_citation_points_at_produced_evidence(timeframe: str, depth: str) -> None:
    frames = {key: _citation_series() for key in ("1D", "4H", "1H", "30m", "15m")}
    report = analyze("TEST", timeframe, depth, frames).payload
    produced = {row["id"] for row in report["evidence"]}
    cited = {eid for row in (*report["sections"], *report["scenarios"]) for eid in row["evidenceIds"]}
    assert report["scenarios"], "scenarios are what cited the missing volume evidence"
    assert cited <= produced
    assert not [row for row in report["evidence"] if row["quality"] == "unknown"]
    assert f"VOL20-{timeframe}" in report["scenarios"][0]["evidenceIds"]


def _citation_series() -> list[Bar]:
    start = datetime(2026, 1, 2, 14, 30, tzinfo=timezone.utc)
    bars, close = [], 100.0
    for i in range(300):
        open_ = close
        close = max(1.0, close + (0.32 if i % 7 < 4 else -0.16) + ((i % 5) - 2) * 0.07)
        bars.append(Bar(t=start + timedelta(days=i), o=open_, h=max(open_, close) + 0.42, l=min(open_, close) - 0.38, c=close, v=1_000_000 + (i % 17) * 75_000))
    return bars


@pytest.mark.parametrize("timeframe", ["1D", "1H"])
def test_a_single_frame_report_cites_only_what_it_has(timeframe: str) -> None:
    report = analyze("TEST", timeframe, "basic", {timeframe: _citation_series()}).payload
    produced = {row["id"] for row in report["evidence"]}
    cited = {eid for row in (*report["sections"], *report["scenarios"]) for eid in row["evidenceIds"]}
    assert cited <= produced and "REGIME" not in cited
