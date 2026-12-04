"""Reader-facing rules: contradictions, section mapping, repetition, rounding."""

from __future__ import annotations

import json

import pytest

from app.narration import generate_narrative
from app.narration.prompt import serialize_fact_bundle
from app.narration.style import compact, digits, polish
from app.narration.validate import validate_narrative
from tests.test_narration import FakeProvider, _report, _valid_payload

EV = "PX-1D"


def _with(kind: str, text: str) -> dict:
    payload = _valid_payload()
    payload["paragraphs"].append({"kind": kind, "text": text, "evidenceIds": [EV]})
    return payload


def _codes(payload: dict) -> set[str]:
    return {issue.code for issue in validate_narrative(payload, _report()).issues}


@pytest.mark.parametrize(
    "text",
    [
        "Volume shows a relative reading of 0.66 compared with the prior 20 sessions, while relative volume data remains unavailable.",
        "RSI14 reads 43.4 on the stored bars. The RSI value is not available for this series.",
    ],
)
def test_a_metric_cannot_be_both_available_and_unavailable(text: str) -> None:
    assert "contradictory_availability" in _codes(_with("uncertainty", text))


def test_contradiction_across_paragraphs() -> None:
    payload = _with("volume", "Relative volume is 0.66 on the stored daily bars.")
    payload["paragraphs"].append({"kind": "uncertainty", "text": "Volume information is unavailable for this report.", "evidenceIds": [EV]})
    assert "contradictory_availability" in _codes(payload)


def test_saying_only_that_something_is_missing_is_fine() -> None:
    assert _codes(_with("uncertainty", "Relative volume is unavailable because RSI14 history is short.")) <= set()


def test_volume_does_not_belong_in_risk_notes() -> None:
    assert "volume_outside_volume_section" in _codes(_with("risk_notes", "Volume is 0.66 of its recent median."))
    assert not _codes(_with("volume", "Volume is 0.66 of its recent median."))


def test_structure_must_not_repeat_the_headline() -> None:
    payload = _valid_payload()
    payload["headline"]["text"] = "Daily structure keeps making higher highs and higher lows"
    payload["paragraphs"][2]["text"] = "Daily structure keeps making higher highs and higher lows."
    assert "headline_repeated" in _codes(payload)


@pytest.mark.parametrize("text", ["The atr percentage is 1.26 on this series.", "The histogram measure is negative here.", "The macdAverageLine is above zero here."])
def test_field_names_are_rejected(text: str) -> None:
    assert "field_name_language" in _codes(_with("momentum", text))


def test_prose_is_rounded_but_versions_and_dates_are_not() -> None:
    assert polish("Resistance at 188.2553, MACD -1.4203.") == "Resistance at 188.26, MACD -1.42."
    assert polish("Engine 1.0.1 on 2026-12-03T21:00:00.000Z at 3.4") == "Engine 1.0.1 on 2026-12-03T21:00:00.000Z at 3.4"


def test_large_numbers_prices_and_percentages_are_written_for_traders() -> None:
    assert polish("Median volume 248036159.5, value 3,480,000,000,000.") == "Median volume 248M, value 3.48T."
    assert polish("Support 186.5, ATR 3.4, RSI 47.8.", {186.5, 3.4}) == "Support 186.50, ATR 3.40, RSI 47.8."
    assert polish("up 1.35 percent, 22 percent of range") == "up 1.35%, 22 percent of range"
    assert (compact(15_577_063), compact(1_234_567), compact(950)) == ("15.6M", "1.23M", "950")


def test_spelled_numbers_become_digits() -> None:
    assert digits("a score of negative three over twenty-one bars") == "a score of -3 over 21 bars"
    assert digits("one of three timeframes") == "one of 3 timeframes"


def test_spelled_numbers_are_checked_like_digits() -> None:
    payload = _with("momentum", "The reading has held for ninety-seven bars on this series.")
    result = generate_narrative(_report(), provider=FakeProvider([json.dumps(payload)]))
    assert any(issue["code"] == "unsupported_number" for issue in result.narrative["validation"]["issues"])


@pytest.mark.parametrize("text,ok", [
    ("Median volume is 15.6M on the stored bars.", True),
    ("Median volume is 15.58M on the stored bars.", True),
    ("Median volume is 16M on the stored bars.", False),
    ("Median volume is 15.9M on the stored bars.", False),
    ("Median volume is 15.6B on the stored bars.", False),
])
def test_compact_figures_must_match_the_exact_value(text: str, ok: bool) -> None:
    assert ("unsupported_number" not in _codes(_with("volume", text))) is ok


def test_a_change_cannot_point_the_wrong_way() -> None:
    assert "wrong_direction" in _codes(_with("momentum", "Price is up 0.21% on the latest stored bar."))
    assert "wrong_direction" not in _codes(_with("momentum", "Price is down 0.21% on the latest stored bar."))


@pytest.mark.parametrize("text,code", [
    ("RSI14 reads 43.4 with a neutral label on this series.", "stiff_phrase"),
    ("The volume is classified as normal on this series.", "stiff_phrase"),
    ("word " * 31 + ".", "sentence_too_long"),
])
def test_tone(text: str, code: str) -> None:
    assert code in _codes(_with("momentum", text))


def test_stored_note_is_rounded_and_the_report_keeps_exact_values() -> None:
    report = _report()
    payload = _with("momentum", "MACD reads 3.4024 on the stored daily bars.")
    result = generate_narrative(report, provider=FakeProvider([json.dumps(payload)]))
    assert result.status == "ok", result.narrative
    assert "3.40 on" in result.narrative["paragraphs"][-1]["text"]
    assert report["facts"]["momentum"]["macd"] == 3.4024
    assert "3.4024" not in serialize_fact_bundle(report)


def test_a_compact_figure_is_not_mistaken_for_a_timeframe() -> None:
    assert "unknown_timeframe" not in _codes(_with("volume", "Median volume is 15M on the stored bars."))
    assert "unknown_timeframe" in _codes(_with("volume", "The 15m view is the comparison here."))


def test_the_model_is_not_told_about_what_a_basic_report_lacks() -> None:
    from app.tools.measure_narration import demo_report

    sent = serialize_fact_bundle(demo_report("AAPL", "basic"))
    assert '"4H"' not in sent and "4H" not in sent and "1H" not in sent
    assert '"label"' not in sent and "aligned_" not in sent
    deep = serialize_fact_bundle(demo_report("AAPL", "deep"))
    assert "4H" in deep and '"regime"' in deep


def test_the_model_is_handed_trader_sentences() -> None:
    from app.tools.measure_narration import demo_report

    report = demo_report("NVDA", "deep")
    sent = serialize_fact_bundle(report)
    assert 'up 1.35% on the day' in sent
    assert "below the current price" in sent and "above the current price" in sent
    assert "timeframes point down" in sent
    assert "RSI is 47.8, neutral" in sent
    for machine in ('"score"', '"agreement"', '"distancePct"', '"percentDistance"', '"rsiLabel"'):
        assert machine not in sent, machine
    # The stored report is untouched.
    assert report["levels"][0]["distancePct"] and report["regime"]["score"] == -3


def test_level_distance_follows_the_sign() -> None:
    from app.narration.prompt import _level_distance

    assert _level_distance(-1.27) == "1.27% below the current price"
    assert _level_distance(0.5) == "0.50% above the current price"
