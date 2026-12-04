"""Reader-facing rules: contradictions, section mapping, repetition, rounding."""

from __future__ import annotations

import json

import pytest

from app.narration import generate_narrative
from app.narration.prompt import serialize_fact_bundle
from app.narration.style import round_prose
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
    assert round_prose("Resistance at 188.2553, MACD -1.4203, volume 15,577,063.5001.") == "Resistance at 188.26, MACD -1.42, volume 15,577,063.50."
    assert round_prose("Engine 1.0.1 on 2026-12-03T21:00:00.000Z at 3.4") == "Engine 1.0.1 on 2026-12-03T21:00:00.000Z at 3.4"


def test_stored_note_is_rounded_and_the_report_keeps_exact_values() -> None:
    report = _report()
    payload = _with("momentum", "MACD reads 3.4024 on the stored daily bars.")
    result = generate_narrative(report, provider=FakeProvider([json.dumps(payload)]))
    assert result.status == "ok", result.narrative
    assert "3.40 on" in result.narrative["paragraphs"][-1]["text"]
    assert report["facts"]["momentum"]["macd"] == 3.4024
    assert "3.4024" not in serialize_fact_bundle(report)
