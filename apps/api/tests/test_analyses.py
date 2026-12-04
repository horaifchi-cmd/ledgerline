"""M4/M5 deterministic analysis, persistence, and narration fallback tests."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.models import Analysis, AnalysisEvidence, AnalysisSection, AnalysisVersion, Entitlement, UsageLedger
from tests.conftest import USER_A, USER_B
from tests.helpers import signed_in

def _run(client: TestClient, key: str = "run-1", symbol: str = "AAPL", timeframe: str = "1D", depth: str = "deep"):
    return client.post(
        "/v1/analyses",
        headers={"Idempotency-Key": key},
        json={"symbol": symbol, "timeframe": timeframe, "depth": depth},
    )

def test_generation_is_deterministic_persisted_and_charged_once(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    first = _run(client)
    assert first.status_code == 201, first.text
    body = first.json()
    assert body["status"] == "succeeded"
    assert body["creditsCharged"] == 3
    assert body["idempotentReplay"] is False
    assert body["engineVersion"] == "1.0.1"
    assert body["methodVersion"].startswith("1.0+")
    assert len(body["outputHash"]) == 64
    assert body["report"]["facts"]["timeframe"] == "1D"
    assert body["narrativeStatus"] == "unavailable"
    assert body["promptVersion"].startswith("m5-narrative-")
    assert body["model"] is None
    assert body["report"]["narrative"]["status"] == "unavailable"
    assert body["report"]["narrative"]["reason"]["code"] == "provider_not_configured"
    assert body["sections"]
    evidence_ids = {row["id"] for row in body["evidence"]}
    assert evidence_ids
    for section in body["sections"]:
        assert set(section["evidenceIds"]) <= evidence_ids
    for scenario in body["report"]["scenarios"]:
        assert set(scenario["evidenceIds"]) <= evidence_ids
        assert "target" not in str(scenario).lower()
        assert "probability" not in str(scenario).lower()
    assert any("synthetic" in item.lower() for item in body["report"]["limitations"])

    replay = _run(client)
    assert replay.status_code == 201
    replay_body = replay.json()
    assert replay_body["id"] == body["id"]
    assert replay_body["idempotentReplay"] is True
    assert replay_body["outputHash"] == body["outputHash"]

    detail = client.get(f"/v1/analyses/{body['id']}")
    assert detail.status_code == 200
    assert detail.json()["outputHash"] == body["outputHash"]
    assert detail.json()["report"]["facts"]["timeframe"] == "1D"

    usage = client.get("/v1/usage").json()
    assert usage["creditsUsed"] == 3
    assert usage["creditsRemaining"] == 57
    assert usage["analysesThisMonth"] == 1

    with SessionLocal() as db:
        analysis_id = uuid.UUID(body["id"])
        analysis = db.get(Analysis, analysis_id)
        assert analysis is not None
        versions = db.query(AnalysisVersion).filter(AnalysisVersion.analysis_id == analysis_id).all()
        assert len(versions) == 1
        assert versions[0].report["outputHash"] == body["outputHash"]
        assert versions[0].prompt_version == body["promptVersion"]
        assert versions[0].model is None
        assert db.query(AnalysisEvidence).filter(AnalysisEvidence.analysis_version_id == versions[0].id).count() == len(body["evidence"])
        assert db.query(AnalysisSection).filter(AnalysisSection.analysis_version_id == versions[0].id).count() == len(body["sections"])
        ledger = db.query(UsageLedger).filter(UsageLedger.analysis_id == analysis_id).one()
        assert ledger.credits_delta == -3
        assert ledger.idempotency_key.endswith(":run-1")

def test_repeated_inputs_produce_identical_hash_across_runs(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    first = _run(client, key="hash-a")
    second = _run(client, key="hash-b")
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    assert first.json()["inputHash"] == second.json()["inputHash"]
    assert first.json()["outputHash"] == second.json()["outputHash"]

def test_preview_is_deterministic_and_does_not_charge(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    first = client.get("/v1/analysis/AAPL", params={"timeframe": "1D", "depth": "deep"})
    second = client.get("/v1/analysis/AAPL", params={"timeframe": "1D", "depth": "deep"})
    assert first.status_code == 200, first.text
    assert second.status_code == 200
    body = first.json()
    assert body["status"] == "ok"
    assert body["outputHash"] == second.json()["outputHash"]
    assert body["inputHash"] == second.json()["inputHash"]
    assert body["creditsRequired"] == 3
    assert "Not a recommendation" not in body["disclaimer"]
    assert client.get("/v1/usage").json()["creditsUsed"] == 0

def test_missing_idempotency_key_is_refused(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    response = client.post("/v1/analyses", json={"symbol": "AAPL", "timeframe": "1D", "depth": "deep"})
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "idempotency_key_required"

def test_free_plan_cannot_run_paid_timeframes_depths_or_advanced(client: TestClient) -> None:
    signed_in(client, USER_B, "b@test.ledgerline.local", plan="free")
    assert _run(client, key="free-4h", timeframe="4H", depth="basic").status_code == 403
    assert _run(client, key="free-deep", timeframe="1D", depth="deep").status_code == 403
    assert _run(client, key="free-adv", timeframe="1D", depth="advanced").status_code == 403
    allowed = _run(client, key="free-ok", timeframe="1D", depth="basic")
    assert allowed.status_code == 201, allowed.text
    assert allowed.json()["creditsCharged"] == 1
    assert allowed.json()["status"] == "succeeded"

def test_advanced_requires_the_entitlement_feature(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="elite")
    assert _run(client, key="adv-off", depth="advanced").status_code == 403
    with SessionLocal() as db:
        entitlement = db.get(Entitlement, USER_A)
        assert entitlement is not None
        entitlement.features = {**entitlement.features, "advancedDepth": True}
        db.commit()
    try:
        allowed = _run(client, key="adv-on", depth="advanced")
        assert allowed.status_code == 201, allowed.text
        assert allowed.json()["creditsCharged"] == 8
        assert allowed.json()["report"]["alignment"]["status"] in {"ok", "unknown"}
        assert allowed.json()["report"]["alignment"]["summary"] in {"aligned_up", "aligned_down", "mixed", "unknown"}
    finally:
        with SessionLocal() as db:
            entitlement = db.get(Entitlement, USER_A)
            assert entitlement is not None
            entitlement.features = {**entitlement.features, "advancedDepth": False}
            db.commit()

def test_cross_account_reads_are_hidden(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    created = _run(client, key="owner-only")
    assert created.status_code == 201
    analysis_id = created.json()["id"]

    bystander = TestClient(client.app)
    signed_in(bystander, USER_B, "b@test.ledgerline.local", plan="free")
    assert bystander.get(f"/v1/analyses/{analysis_id}").status_code == 404
    assert bystander.get("/v1/analyses/not-a-uuid").status_code == 404

def test_insufficient_credits_does_not_persist_or_charge(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    with SessionLocal() as db:
        entitlement = db.get(Entitlement, USER_A)
        assert entitlement is not None
        entitlement.credits_per_period = 2
        db.commit()
    try:
        response = _run(client, key="too-expensive")
        assert response.status_code == 402
        assert response.json()["detail"]["code"] == "insufficient_credits"
        with SessionLocal() as db:
            assert db.query(Analysis).filter(Analysis.user_id == USER_A).count() == 0
            assert db.query(UsageLedger).filter(UsageLedger.user_id == USER_A).count() == 0
    finally:
        with SessionLocal() as db:
            entitlement = db.get(Entitlement, USER_A)
            assert entitlement is not None
            entitlement.credits_per_period = 60
            db.commit()
