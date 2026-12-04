"""Deterministic analysis engine.

The engine accepts only closed bars. It has no clock, network, database, model,
or randomness dependency. Same normalized bars and parameters produce the same
input and output hashes.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from math import isfinite
from statistics import median
from typing import Any
from zoneinfo import ZoneInfo

from .config import (
    CONFIG,
    ENGINE_VERSION,
    EXCHANGE_TZ,
    METHOD_VERSION,
    REPORT_SCHEMA_VERSION,
    REQUIRED_BARS,
    TIMEFRAMES,
    timeframe_label,
)
from .hashing import stable_hash
from .indicators import (
    atr,
    bars_since_histogram_cross,
    ema,
    macd,
    percentile_rank,
    rsi,
    true_ranges,
)
from .levels import build_levels
from .regime import alignment_matrix, classify_regime
from .scenarios import build_scenarios
from .structure import break_of_structure, classify_structure, find_pivots
from .types import AnalysisError, Bar, Report

DEPTHS = ("basic", "deep", "advanced")

def normalize_bars(bars: Sequence[Bar], timeframe: str) -> tuple[Bar, ...]:
    if timeframe not in TIMEFRAMES:
        raise AnalysisError("unsupported_timeframe", f"{timeframe!r} is not a supported timeframe.")
    if not bars:
        raise AnalysisError("bars_unavailable", "No bars were supplied.")

    ordered = sorted(bars, key=lambda bar: bar.t)
    sources = {bar.source for bar in ordered}
    adjustments = {bool(bar.adjusted) for bar in ordered}
    if len(sources) != 1:
        raise AnalysisError("mixed_provider", "Bars mix providers and cannot be one series.")
    if len(adjustments) != 1:
        raise AnalysisError("mixed_adjustment", "Bars mix adjustment states and cannot be one series.")

    seen: dict[datetime, Bar] = {}
    for bar in ordered:
        if bar.t.tzinfo is None or bar.t.utcoffset() is None:
            raise AnalysisError("naive_timestamp", "Every bar timestamp must be timezone-aware UTC.")
        values = (bar.o, bar.h, bar.l, bar.c)
        if any(not isfinite(float(value)) or float(value) <= 0 for value in values):
            raise AnalysisError("invalid_price", "Bars must carry finite and positive OHLC prices.")
        if bar.v < 0:
            raise AnalysisError("invalid_volume", "Bar volume cannot be negative.")
        if bar.h < max(bar.o, bar.c) or bar.l > min(bar.o, bar.c) or bar.h < bar.l:
            raise AnalysisError("invalid_ohlc", "Bar high/low do not contain open/close.")
        utc = bar.t.astimezone(UTC)
        if utc in seen:
            if seen[utc] != bar:
                raise AnalysisError("duplicate_timestamp", "Two different bars share one timestamp.")
            continue
        seen[utc] = Bar(
            t=utc,
            o=float(bar.o),
            h=float(bar.h),
            l=float(bar.l),
            c=float(bar.c),
            v=int(bar.v),
            source=bar.source,
            adjusted=bool(bar.adjusted),
        )
    return tuple(seen[key] for key in sorted(seen))

def compute_frame(timeframe: str, bars: Sequence[Bar], exchange_tz: str = EXCHANGE_TZ) -> dict[str, Any]:
    if len(bars) < 2:
        return {
            "timeframe": timeframe,
            "count": len(bars),
            "required": REQUIRED_BARS,
            "status": "insufficient_history",
            "asOf": bars[-1].t.isoformat() if bars else None,
        }

    closes = [float(bar.c) for bar in bars]
    last = closes[-1]
    prev = closes[-2]
    ema20_values = ema(closes, 20)
    ema50_values = ema(closes, 50)
    ema200_values = ema(closes, 200)
    atr_values = atr(bars, CONFIG.atr_period)
    rsi_values = rsi(closes, CONFIG.rsi_period)
    macd_line, macd_signal, histogram = macd(
        closes, CONFIG.macd_fast, CONFIG.macd_slow, CONFIG.macd_signal
    )

    ema20 = _last(ema20_values)
    ema50 = _last(ema50_values)
    ema200 = _last(ema200_values)
    atr_value = _last(atr_values)
    rsi_value = _last(rsi_values)
    macd_last = _last(macd_line)
    macd_signal_last = _last(macd_signal)
    histogram_last = _last(histogram)
    slope20 = _slope(ema20_values, atr_values, CONFIG.slope_bars)
    slope50 = _slope(ema50_values, atr_values, CONFIG.slope_bars)

    trend_votes = [
        (last > ema20) if ema20 is not None else None,
        (ema20 > ema50) if ema20 is not None and ema50 is not None else None,
        (slope20 > 0) if slope20 is not None else None,
        (last > ema50) if ema50 is not None else None,
    ]
    available_votes = [bool(v) for v in trend_votes if v is not None]
    score = sum(available_votes)
    trend_label = "uptrend" if score >= 3 else "downtrend" if score <= 1 else "range"

    valid_atrs = [float(value) for value in atr_values if value is not None]
    atr_pct = atr_value / last * 100 if atr_value is not None and last else None
    atr_percentile = percentile_rank(valid_atrs, atr_value) if atr_value is not None else None
    volatility_label = _volatility_label(atr_percentile, atr_pct)

    volume = _relative_volume(bars, timeframe, exchange_tz)
    pivots = find_pivots(bars, CONFIG.pivot_bars)
    structure = classify_structure(pivots)
    levels = build_levels(bars, timeframe, atr_value, ema20, ema50, pivots)
    breaks = break_of_structure(bars, pivots, atr_value)

    windows = 200 if timeframe == "1D" else CONFIG.range_min_bars
    window = bars[-windows:] if len(bars) >= CONFIG.range_min_bars else bars
    high_bar = max(window, key=lambda bar: float(bar.h))
    low_bar = min(window, key=lambda bar: float(bar.l))
    high = float(high_bar.h)
    low = float(low_bar.l)
    range_position = (last - low) / (high - low) * 100 if high > low else None

    as_of = bars[-1].t.astimezone(UTC).isoformat()
    return {
        "timeframe": timeframe,
        "label": timeframe_label(timeframe),
        "count": len(bars),
        "required": REQUIRED_BARS,
        "status": "ok" if len(bars) >= REQUIRED_BARS else "insufficient_history",
        "asOf": as_of,
        "source": bars[-1].source,
        "adjusted": bool(bars[-1].adjusted),
        "price": {
            "last": _round(last),
            "prevClose": _round(prev),
            "changePct": _round((last - prev) / prev * 100, 2) if prev else 0.0,
            "high": _round(float(bars[-1].h)),
            "low": _round(float(bars[-1].l)),
        },
        "trend": {
            "ema20": _round(ema20),
            "ema50": _round(ema50),
            "ema200": _round(ema200),
            "ema20SlopeAtr": _round(slope20, 4),
            "ema50SlopeAtr": _round(slope50, 4),
            "label": trend_label,
            "score": score,
            "votes": [bool(value) for value in trend_votes if value is not None],
        },
        "momentum": {
            "rsi14": _round(rsi_value, 1),
            "rsiLabel": _rsi_label(rsi_value),
            "macd": _round(macd_last, 4),
            "macdSignal": _round(macd_signal_last, 4),
            "macdHistogram": _round(histogram_last, 4),
            "histogramAtr": _round(histogram_last / atr_value, 3) if histogram_last is not None and atr_value else None,
            "barsSinceCross": bars_since_histogram_cross(histogram),
        },
        "volatility": {
            "atr14": _round(atr_value),
            "atrPct": _round(atr_pct, 2),
            "atrPercentile": atr_percentile,
            "label": volatility_label,
        },
        "volume": volume,
        "structure": {
            "label": structure["label"],
            "direction": structure["direction"],
            "note": structure["note"],
            "pivots": structure["pivots"],
            "breaks": breaks,
        },
        "levels": levels,
        "range": {
            "windowBars": len(window),
            "high": _round(high),
            "low": _round(low),
            "highAt": high_bar.t.isoformat(),
            "lowAt": low_bar.t.isoformat(),
            "positionPct": _round(range_position, 1),
        },
    }

def analyze(
    symbol: str,
    timeframe: str,
    depth: str,
    series: Mapping[str, Sequence[Bar]],
    *,
    exchange_tz: str = EXCHANGE_TZ,
) -> Report:
    if depth not in DEPTHS:
        raise AnalysisError("unsupported_depth", f"{depth!r} is not a supported depth.")
    if not symbol or not symbol.strip():
        raise AnalysisError("invalid_symbol", "A symbol is required.")
    if timeframe not in TIMEFRAMES:
        raise AnalysisError("unsupported_timeframe", f"{timeframe!r} is not a supported timeframe.")

    normalized: dict[str, tuple[Bar, ...]] = {}
    for key in TIMEFRAMES:
        if key in series:
            normalized[key] = normalize_bars(series[key], key)
    if timeframe not in normalized:
        raise AnalysisError("bars_unavailable", f"No {timeframe} bars were supplied.")

    bars = normalized[timeframe]
    input_hash = _input_hash(symbol, timeframe, depth, normalized)
    data_as_of = bars[-1].t.astimezone(UTC).isoformat() if bars else None

    if len(bars) < REQUIRED_BARS:
        report = _incomplete_report(symbol, timeframe, depth, len(bars), data_as_of, input_hash)
        report["outputHash"] = stable_hash({**report, "outputHash": None})
        return Report(payload=report, output_hash=report["outputHash"])

    frame_facts = {key: compute_frame(key, value, exchange_tz) for key, value in normalized.items()}
    facts = frame_facts[timeframe]
    regime = classify_regime(frame_facts)
    alignment = alignment_matrix(frame_facts)
    evidence = _build_evidence(facts, regime, alignment, timeframe)
    primary_levels = facts["levels"]
    scenarios = build_scenarios(
        timeframe,
        float(facts["price"]["last"]),
        primary_levels,
        regime,
        facts["volatility"]["atr14"],
        facts["trend"]["ema20"],
        1.5,
    )
    strength = _evidence_strength(frame_facts, regime, alignment, facts)
    limitations = _limitations(facts, normalized, regime, alignment)

    sections = _sections(symbol, timeframe, facts, regime, alignment, scenarios, strength, limitations)
    evidence_by_id = {item["id"]: item for item in evidence}
    referenced = sorted({eid for section in sections for eid in section["evidenceIds"]} | {
        eid for scenario in scenarios for eid in scenario["evidenceIds"]
    })
    missing = [eid for eid in referenced if eid not in evidence_by_id]
    if missing:
        # A citation must point at a produced fact. Never paper over a gap.
        raise AnalysisError("evidence_missing", "The report cites evidence that was not produced: " + ", ".join(missing))

    report: dict[str, Any] = {
        "schemaVersion": REPORT_SCHEMA_VERSION,
        "engineVersion": ENGINE_VERSION,
        "methodVersion": METHOD_VERSION,
        "symbol": symbol.upper(),
        "timeframe": timeframe,
        "timeframeLabel": timeframe_label(timeframe),
        "depth": depth,
        "status": "ok",
        "dataAsOf": data_as_of,
        "inputHash": input_hash,
        "outputHash": None,
        "facts": facts,
        "frames": {
            key: {
                "timeframe": value["timeframe"],
                "count": value["count"],
                "status": value["status"],
                "price": value["price"],
                "trend": value["trend"],
                "volatility": value["volatility"],
                "structure": {
                    "label": value["structure"]["label"],
                    "direction": value["structure"]["direction"],
                },
            }
            for key, value in frame_facts.items()
        },
        "regime": regime,
        "alignment": alignment,
        "evidenceStrength": strength,
        "levels": primary_levels,
        "scenarios": scenarios,
        "evidence": sorted(evidence_by_id.values(), key=lambda row: row["id"]),
        "sections": sections,
        "limitations": limitations,
    }
    report["outputHash"] = stable_hash(report)
    return Report(payload=report, output_hash=report["outputHash"])

def build_preview(
    symbol: str,
    timeframe: str,
    depth: str,
    series: Mapping[str, Sequence[Bar]],
    *,
    exchange_tz: str = EXCHANGE_TZ,
) -> Report:
    """A non-persisted deterministic preview with the same contract as a stored run."""
    return analyze(symbol, timeframe, depth, series, exchange_tz=exchange_tz)

def _incomplete_report(
    symbol: str, timeframe: str, depth: str, count: int, data_as_of: str | None, input_hash: str
) -> dict[str, Any]:
    message = f"Only {count} of the {REQUIRED_BARS} closed bars required for {timeframe} are stored."
    return {
        "schemaVersion": REPORT_SCHEMA_VERSION,
        "engineVersion": ENGINE_VERSION,
        "methodVersion": METHOD_VERSION,
        "symbol": symbol.upper(),
        "timeframe": timeframe,
        "timeframeLabel": timeframe_label(timeframe),
        "depth": depth,
        "status": "insufficient_history",
        "dataAsOf": data_as_of,
        "inputHash": input_hash,
        "outputHash": None,
        "facts": None,
        "frames": {},
        "regime": {"status": "insufficient_evidence", "label": "insufficient_evidence", "votes": [], "agreement": 0, "score": 0, "checks": [], "passed": [], "missing": list(TIMEFRAMES), "note": message},
        "alignment": {"status": "unknown", "summary": "unknown", "frames": [], "matrix": [], "note": message},
        "evidenceStrength": {"label": "insufficient", "agreement": 0, "evidenceTypes": [], "note": message},
        "levels": [],
        "scenarios": [],
        "evidence": [],
        "sections": [
            {
                "key": "data_quality",
                "title": "Data quality",
                "status": "insufficient_history",
                "body": message + " Nothing was estimated and no substitute window was used.",
                "evidenceIds": [],
            }
        ],
        "limitations": [message],
    }

def _input_hash(symbol: str, timeframe: str, depth: str, series: Mapping[str, tuple[Bar, ...]]) -> str:
    payload = {
        "engineVersion": ENGINE_VERSION,
        "methodVersion": METHOD_VERSION,
        "symbol": symbol.upper(),
        "timeframe": timeframe,
        "depth": depth,
        "series": {
            key: [
                {
                    "t": bar.t.isoformat(),
                    "o": bar.o,
                    "h": bar.h,
                    "l": bar.l,
                    "c": bar.c,
                    "v": bar.v,
                    "source": bar.source,
                    "adjusted": bar.adjusted,
                }
                for bar in bars
            ]
            for key, bars in sorted(series.items())
        },
    }
    return stable_hash(payload)

def _last(values: Sequence[float | None]) -> float | None:
    return float(values[-1]) if values and values[-1] is not None else None

def _slope(values: Sequence[float | None], atrs: Sequence[float | None], bars: int) -> float | None:
    if len(values) <= bars:
        return None
    current = values[-1]
    previous = values[-1 - bars]
    current_atr = atrs[-1]
    if current is None or previous is None or current_atr is None or current_atr <= 0:
        return None
    return (current - previous) / current_atr

def _round(value: float | None, places: int = 2) -> float | None:
    if value is None or not isfinite(float(value)):
        return None
    return round(float(value), places)

def _rsi_label(value: float | None) -> str:
    if value is None:
        return "Unavailable"
    if value >= CONFIG.rsi_overbought:
        return "Overbought"
    if value <= CONFIG.rsi_oversold:
        return "Oversold"
    if value >= 55:
        return "Firm"
    if value <= 45:
        return "Soft"
    return "Neutral"

def _volatility_label(percentile: int | None, atr_pct: float | None) -> str:
    if percentile is None:
        return "Unavailable"
    if percentile < 20:
        return "compressed"
    if percentile < 80:
        return "normal"
    if percentile < 95:
        return "elevated"
    return "extreme"

def _relative_volume(bars: Sequence[Bar], timeframe: str, exchange_tz: str) -> dict[str, Any]:
    if len(bars) < 21:
        return {"status": "insufficient_history", "relative": None, "median": None, "sampleSize": max(len(bars) - 1, 0), "required": 20, "label": "Unavailable"}
    latest = bars[-1]
    if timeframe == "1D":
        sample = [float(bar.v) for bar in bars[-21:-1]]
        label = "prior 20 daily bars"
        bucket_note = "daily volume compared with the prior 20 sessions"
    else:
        tz = ZoneInfo(exchange_tz)
        slot = latest.t.astimezone(tz).strftime("%H:%M")
        prior = [
            float(bar.v)
            for bar in bars[:-1]
            if bar.t.astimezone(tz).strftime("%H:%M") == slot
        ][-CONFIG.relative_volume_window:]
        sample = prior
        label = f"same {slot} slot over prior sessions"
        bucket_note = f"intraday volume compared with the {slot} slot; {len(prior)} prior buckets"
        if len(sample) < CONFIG.relative_volume_min_buckets:
            return {
                "status": "insufficient_history",
                "relative": None,
                "median": round(median(sample), 2) if sample else None,
                "sampleSize": len(sample),
                "required": CONFIG.relative_volume_min_buckets,
                "label": "Unavailable",
                "note": bucket_note + f"; {CONFIG.relative_volume_min_buckets} required",
            }
    baseline = float(median(sample))
    relative = float(latest.v) / baseline if baseline > 0 else None
    return {
        "status": "ok",
        "relative": _round(relative, 2),
        "median": _round(baseline, 2),
        "sampleSize": len(sample),
        "required": CONFIG.relative_volume_min_buckets if timeframe != "1D" else 20,
        "label": "Above normal" if relative is not None and relative >= 1.5 else "Below normal" if relative is not None and relative <= 0.5 else "Normal",
        "note": bucket_note,
    }

def _build_evidence(facts: dict[str, Any], regime: dict[str, Any], alignment: dict[str, Any], timeframe: str) -> list[dict[str, Any]]:
    as_of = facts["asOf"]
    source = f"bars:{timeframe}"

    def item(eid: str, kind: str, value: dict[str, Any], source_ref: str = source, observed: str | None = as_of) -> dict[str, Any]:
        return {"id": eid, "type": kind, "value": value, "source": source_ref, "observedAt": observed, "quality": "synthetic" if facts.get("source") == "fixture-synthetic" else "reported"}

    evidence = [
        item(f"PX-{timeframe}", "price", facts["price"]),
        item(f"EMA20-{timeframe}", "trend", facts["trend"]),
        item(f"EMA50-{timeframe}", "trend", {"ema50": facts["trend"]["ema50"], "slopeAtr": facts["trend"]["ema50SlopeAtr"]}),
        item(f"RSI14-{timeframe}", "momentum", facts["momentum"]),
        item(f"MACD-{timeframe}", "momentum", {"macd": facts["momentum"]["macd"], "signal": facts["momentum"]["macdSignal"], "histogramAtr": facts["momentum"]["histogramAtr"], "barsSinceCross": facts["momentum"]["barsSinceCross"]}),
        item(f"ATR14-{timeframe}", "volatility", facts["volatility"]),
        item(f"VOL20-{timeframe}", "volume", facts["volume"]),
        item(f"STRUCT-{timeframe}", "structure", {"label": facts["structure"]["label"], "direction": facts["structure"]["direction"], "note": facts["structure"]["note"], "breaks": facts["structure"]["breaks"]}),
        item(f"RANGE-{timeframe}", "range", facts["range"]),
    ]
    for index, level in enumerate(facts["levels"], start=1):
        evidence.append(
            item(str(level["id"]), "level", {"price": level["price"], "role": level["role"], "sources": level["sources"], "touches": level["touches"], "strength": level["strength"], "distancePct": level["distancePct"]})
        )
    if regime.get("status") == "ok":
        evidence.append(item("REGIME", "regime", regime, source_ref="1D/4H/1H"))
    if alignment.get("status") == "ok":
        evidence.append(item("MTF-ALIGN", "alignment", alignment, source_ref="1D/4H/1H"))
    return evidence

def _evidence_strength(facts_by_tf: dict[str, dict[str, Any]], regime: dict[str, Any], alignment: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    if regime.get("status") != "ok":
        return {"label": "insufficient", "agreement": 0, "evidenceTypes": [], "note": "Regime evidence is incomplete; no strength label is assigned."}
    direction = 1 if int(regime["score"]) > 0 else -1 if int(regime["score"]) < 0 else 0
    signals: list[tuple[str, int]] = []
    trend_direction = 1 if facts["trend"]["label"] == "uptrend" else -1 if facts["trend"]["label"] == "downtrend" else 0
    signals.append(("trend", trend_direction))
    signals.append(("structure", int(facts["structure"]["direction"])))
    momentum = 0
    if facts["momentum"]["rsi14"] is not None:
        if facts["momentum"]["rsi14"] >= 55:
            momentum = 1
        elif facts["momentum"]["rsi14"] <= 45:
            momentum = -1
    if momentum == 0 and facts["momentum"]["macdHistogram"] is not None:
        momentum = 1 if facts["momentum"]["macdHistogram"] > 0 else -1
    signals.append(("momentum", momentum))
    levels = facts["levels"]
    nearest = min(levels, key=lambda row: abs(float(row["distanceAtr"])), default=None)
    level_direction = 0
    if nearest is not None and int(nearest["touches"]) >= 2:
        level_direction = 1 if nearest["role"] == "Support" else -1
    signals.append(("level_reaction", level_direction))
    available_types = ["trend", "structure", "momentum", "level_reaction", "volatility", "volume"]
    agreement = sum(1 for _, signal in signals if direction != 0 and signal == direction)
    conflicts = sum(1 for _, signal in signals if direction != 0 and signal == -direction)
    complete = all(tf in facts_by_tf and facts_by_tf[tf]["count"] >= REQUIRED_BARS for tf in ("1D", "4H", "1H"))
    aligned = alignment.get("summary") == ("aligned_up" if direction > 0 else "aligned_down") if direction != 0 else False
    if not complete:
        label = "insufficient"
    elif conflicts >= 2 or alignment.get("summary") == "mixed":
        label = "conflicting"
    elif agreement >= 3 and aligned and facts["volume"]["status"] == "ok":
        label = "strong"
    elif agreement >= 2 and complete:
        label = "moderate"
    elif agreement >= 1:
        label = "weak"
    else:
        label = "conflicting"
    return {
        "label": label,
        "agreement": agreement,
        "evidenceTypes": available_types,
        "note": "A descriptive count of independent evidence types, not a probability.",
    }

def _limitations(facts: dict[str, Any], series: Mapping[str, tuple[Bar, ...]], regime: dict[str, Any], alignment: dict[str, Any]) -> list[str]:
    limitations: list[str] = []
    if facts.get("source") == "fixture-synthetic":
        limitations.append("Input bars are synthetic fixtures, delayed, and not licensed market data.")
    limitations.append("Levels and scenarios describe structure; they are not trade recommendations or forecasts.")
    if facts["volume"]["status"] != "ok":
        limitations.append(str(facts["volume"].get("note") or "Relative volume is unavailable for this timeframe."))
    if regime.get("status") != "ok":
        limitations.append("Regime is insufficient_evidence because 1D, 4H, and 1H history is incomplete.")
    if alignment.get("summary") == "mixed":
        limitations.append("Timeframes conflict. The report shows the conflict instead of averaging it away.")
    limitations.append("No target prices, probabilities, expected returns, or execution path are produced.")
    return limitations

def _sections(symbol: str, timeframe: str, facts: dict[str, Any], regime: dict[str, Any], alignment: dict[str, Any], scenarios: list[dict[str, Any]], strength: dict[str, Any], limitations: list[str]) -> list[dict[str, Any]]:
    last = facts["price"]["last"]
    change = facts["price"]["changePct"]
    direction = "above" if change >= 0 else "below"
    vol = facts["volume"]
    volume_text = (
        f"Volume was {vol['relative']:.2f}x the {vol['note']}."
        if vol["status"] == "ok" and vol["relative"] is not None
        else f"Relative volume is unavailable: {vol.get('note', 'insufficient bucket history')}."
    )
    level = facts["levels"][0] if facts["levels"] else None
    level_text = (
        f"The nearest ranked level is {level['role'].lower()} at {level['price']:.2f}, {level['distanceAtr']:.2f} ATR from the close."
        if level
        else "No level passed the documented tests in this window."
    )
    regime_text = (
        f"Regime is {regime['label']} with a vote sum of {regime['score']:+d} and {regime['agreement']} of 3 timeframes agreeing."
        if regime["status"] == "ok"
        else "Regime is insufficient_evidence; 1D, 4H, and 1H complete windows are required."
    )
    alignment_text = f"Multi-timeframe alignment is {alignment['summary'].replace('_', ' ')}."
    scenario_text = (
        "Scenarios are conditional on structure and each carries a trigger, confirmation, invalidation, and evidence ids."
        if scenarios
        else "No valid setup is available: support, resistance, and ATR facts are required before scenarios are generated."
    )
    return [
        {"key": "summary", "title": "Summary", "status": "ok", "body": f"{symbol.upper()} {timeframe} closed at {last:.2f}, {abs(change):.2f}% {direction} the prior close. {volume_text}", "evidenceIds": [f"PX-{timeframe}", f"RSI14-{timeframe}", f"VOL20-{timeframe}"]},
        {"key": "trend", "title": "Trend", "status": "ok", "body": f"EMA 20 is {facts['trend']['ema20']:.2f} and EMA 50 is {facts['trend']['ema50']:.2f}; the 20-period slope is {facts['trend']['ema20SlopeAtr']:.2f} ATR over five bars. {regime_text}", "evidenceIds": [f"EMA20-{timeframe}", f"EMA50-{timeframe}", *(["REGIME"] if regime["status"] == "ok" else [])]},
        {"key": "structure", "title": "Structure", "status": "ok" if facts["structure"]["direction"] else "insufficient_evidence", "body": f"{facts['structure']['label']}. {facts['structure']['note']} {len(facts['structure']['breaks'])} close-based break events were recorded in this window.", "evidenceIds": [f"STRUCT-{timeframe}"]},
        {"key": "momentum", "title": "Momentum", "status": "ok", "body": f"RSI 14 is {facts['momentum']['rsi14']:.1f} ({facts['momentum']['rsiLabel'].lower()}); the MACD histogram is {facts['momentum']['histogramAtr']:.2f} ATR from the signal line.", "evidenceIds": [f"RSI14-{timeframe}", f"MACD-{timeframe}"]},
        {"key": "volatility", "title": "Volatility", "status": "ok" if facts["volatility"]["atrPercentile"] is not None else "insufficient_history", "body": f"ATR 14 is {facts['volatility']['atr14']:.2f} ({facts['volatility']['atrPct']:.2f}% of close), at the {facts['volatility']['atrPercentile']}th percentile of the trailing sample. Realized range is {facts['volatility']['label']}.", "evidenceIds": [f"ATR14-{timeframe}"]},
        {"key": "levels", "title": "Levels", "status": "ok" if facts["levels"] else "insufficient_evidence", "body": f"{len(facts['levels'])} levels passed the 0.35 ATR cluster rule. {level_text}", "evidenceIds": [str(row["id"]) for row in facts["levels"]]},
        {"key": "volume", "title": "Volume", "status": "ok" if vol["status"] == "ok" else "insufficient_history", "body": volume_text, "evidenceIds": [f"VOL20-{timeframe}"]},
        {"key": "alignment", "title": "Multi-timeframe", "status": "ok" if alignment["status"] == "ok" else "insufficient_evidence", "body": alignment_text, "evidenceIds": ["MTF-ALIGN"] if alignment["status"] == "ok" else []},
        {"key": "scenarios", "title": "Scenarios", "status": "ok" if scenarios else "insufficient_evidence", "body": scenario_text + " " + strength["note"], "evidenceIds": sorted({eid for scenario in scenarios for eid in scenario["evidenceIds"]})},
        {"key": "limitations", "title": "Limitations", "status": "ok", "body": " ".join(limitations), "evidenceIds": []},
    ]
