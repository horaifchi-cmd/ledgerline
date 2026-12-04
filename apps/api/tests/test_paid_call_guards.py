"""A model call must never happen for a run that cannot be charged or is a replay."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import time
import uuid

import pytest
from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.models import AnalysisVersion, Entitlement
from app.narration import generate_narrative
from app.routers import analyses as router
from app.tools.narrate_version import Refused, narrate_version
from tests.conftest import USER_A
from tests.helpers import signed_in
from tests.test_narration import FakeProvider


@pytest.fixture()
def calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    seen: list[str] = []

    def spy(report):
        seen.append(report["symbol"])
        time.sleep(0.2)
        return generate_narrative(report)

    monkeypatch.setattr(router, "generate_narrative", spy)
    return seen


def _client() -> TestClient:
    from app.main import app

    return signed_in(TestClient(app), USER_A, "a@test.ledgerline.local")


def _run(client: TestClient, key: str):
    return client.post(
        "/v1/analyses", headers={"Idempotency-Key": key}, json={"symbol": "AAPL", "timeframe": "1D", "depth": "deep"}
    )


def _set_credits(credits: int) -> None:
    with SessionLocal() as db:
        db.get(Entitlement, USER_A).credits_per_period = credits
        db.commit()


@pytest.fixture()
def restore_credits():
    yield
    _set_credits(60)


def test_no_model_call_without_credits(calls: list[str], restore_credits) -> None:
    _set_credits(2)
    response = _run(_client(), "broke")
    assert response.status_code == 402
    assert calls == []


def test_simultaneous_identical_requests_call_the_model_once(calls: list[str]) -> None:
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: _run(_client(), "twice"), range(2)))
    assert len({response.json()["id"] for response in responses}) == 1
    assert len(calls) == 1


def test_regeneration_replay_does_not_call_the_model_again(calls: list[str]) -> None:
    client = _client()
    analysis_id = _run(client, "base").json()["id"]
    for _ in range(2):
        response = client.post(f"/v1/analyses/{analysis_id}/regenerate", headers={"Idempotency-Key": "regen"}, json={})
        assert response.status_code == 200, response.text
    assert len(calls) == 2


def test_narrate_version_adds_a_note_once_without_charging() -> None:
    client = _client()
    body = _run(client, "to-narrate").json()
    with SessionLocal() as db:
        version = db.query(AnalysisVersion).filter(AnalysisVersion.analysis_id == uuid.UUID(body["id"])).one()
        version_id = version.id
        ids = [row["id"] for row in version.report["evidence"]][:1]
    paragraph = {"kind": "summary", "text": "The stored evidence is synthetic and limited to this report.", "evidenceIds": ids}
    note = {
        "schemaVersion": "1.0",
        "headline": {"text": "Stored evidence review", "evidenceIds": ids},
        "paragraphs": [paragraph] * 4,
    }
    provider = FakeProvider([json.dumps(note)])
    with SessionLocal() as db, pytest.raises(Refused):
        narrate_version(db, version_id, provider=provider)
    assert provider.calls == []

    with SessionLocal() as db:
        result = narrate_version(db, version_id, provider=provider, demo_user_id=USER_A)
    assert result.status == "ok", result.narrative
    after = client.get(f"/v1/analyses/{body['id']}").json()
    assert after["narrativeStatus"] == "ok"
    assert len(after["versions"]) == 1
    assert after["outputHash"] == body["outputHash"]
    assert client.get("/v1/usage").json()["creditsUsed"] == body["creditsCharged"]

    with SessionLocal() as db, pytest.raises(Refused):
        narrate_version(db, version_id, provider=provider, demo_user_id=USER_A)
    assert len(provider.calls) == 1
