"""Analysis-scoped copilot: grounding, citations, scope, and no billing."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.copilot import answer_analysis_question
from tests.conftest import USER_A, USER_B
from tests.helpers import signed_in

def _create(client: TestClient, key: str = "copilot-run-1") -> dict:
    response = client.post(
        "/v1/analyses",
        headers={"Idempotency-Key": key},
        json={"symbol": "AAPL", "timeframe": "1D", "depth": "deep"},
    )
    assert response.status_code == 201, response.text
    return response.json()

def _ask(client: TestClient, analysis_id: str, question: str):
    return client.post(f"/v1/analyses/{analysis_id}/copilot", json={"question": question})

def test_answer_is_grounded_in_report_evidence() -> None:
    report = {
        "sections": [
            {"key": "trend", "body": "EMA 20 is above EMA 50.", "evidenceIds": ["EMA20-1D", "UNKNOWN"]},
        ],
        "evidence": [{"id": "EMA20-1D", "type": "trend", "value": {"ema20": 1.0}}],
        "limitations": ["Synthetic fixture data."],
    }
    answer = answer_analysis_question(report, "What is the trend?")
    assert answer["intent"] == "trend"
    assert answer["answer"] == "EMA 20 is above EMA 50."
    assert answer["evidenceIds"] == ["EMA20-1D"]
    assert answer["mode"] == "deterministic"
    assert answer["provider"] == "none"
    assert answer["limitations"] == ["Synthetic fixture data."]

def test_out_of_scope_and_advice_questions_are_refused_without_evidence() -> None:
    report = {"sections": [], "evidence": [], "limitations": []}
    for question in ("Is this a good buy?", "What is the weather?", "Should I sell now?"):
        answer = answer_analysis_question(report, question)
        assert answer["intent"] == "out_of_scope"
        assert answer["evidenceIds"] == []
        assert "advice" in answer["answer"].lower() or "scoped" in answer["answer"].lower()

def test_api_returns_citations_and_does_not_charge(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    analysis = _create(client)
    before = client.get("/v1/usage").json()

    response = _ask(client, analysis["id"], "Where are the levels?")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["analysisId"] == analysis["id"]
    assert body["intent"] == "levels"
    assert body["mode"] == "deterministic"
    assert body["provider"] == "none"
    assert body["evidenceIds"]
    stored_ids = {row["id"] for row in analysis["evidence"]}
    assert set(body["evidenceIds"]) <= stored_ids
    assert any("synthetic" in item.lower() for item in body["limitations"])
    assert "target" not in body["answer"].lower()
    assert "probability" not in body["answer"].lower()

    after = client.get("/v1/usage").json()
    assert after["creditsUsed"] == before["creditsUsed"]
    assert after["analysesThisMonth"] == before["analysesThisMonth"]

def test_unknown_analysis_and_other_user_are_404(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    analysis = _create(client, key="copilot-scope-1")
    missing = _ask(client, "00000000-0000-4000-8000-000000000099", "What is the trend?")
    assert missing.status_code == 404

    signed_in(client, USER_B, "b@test.ledgerline.local", plan="free")
    denied = _ask(client, analysis["id"], "What is the trend?")
    assert denied.status_code == 404
    assert denied.json()["detail"]["code"] == "analysis_not_found"

def test_invalid_question_and_markup_are_rejected(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    analysis = _create(client, key="copilot-input-1")
    short = _ask(client, analysis["id"], "hi")
    assert short.status_code == 422
    markup = _ask(client, analysis["id"], "<script>What is the trend?</script>")
    assert markup.status_code == 422
    assert markup.json()["detail"]["code"] == "question_invalid"

def test_answer_numbers_exist_in_the_stored_report(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    analysis = _create(client, key="copilot-numbers-1")
    serialized = json.dumps(analysis["report"])
    for question in ("Summarize this analysis", "What is the momentum?", "What is the volatility?", "Where are the levels?"):
        response = _ask(client, analysis["id"], question)
        assert response.status_code == 200
        body = response.json()
        assert body["evidenceIds"]
        for token in body["answer"].replace(",", "").split():
            cleaned = token.strip(".;:()[]%xX")
            if cleaned and (cleaned[0].isdigit() or (cleaned[0] in "+-" and cleaned[1:2].isdigit())):
                assert cleaned in serialized, (question, cleaned)
