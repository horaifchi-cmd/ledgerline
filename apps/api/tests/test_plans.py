"""One plans file; the Free plan is enforced from it."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.db import SessionLocal
from app.models import Analysis, Entitlement
from app.narration import generate_narrative
from app.plans import plan_for
from app.repositories.auth import FREE_PLAN
from app.routers import analyses as router
from tests.conftest import USER_B
from tests.helpers import signed_in


@pytest.fixture()
def free(client: TestClient):
    with SessionLocal() as db:
        row = db.get(Entitlement, USER_B)
        before = row.credits_per_period
        row.credits_per_period = 5
        db.commit()
    yield signed_in(client, USER_B, "b@test.ledgerline.local", plan="free")
    with SessionLocal() as db:
        db.get(Entitlement, USER_B).credits_per_period = before
        db.commit()


def _run(client, key, timeframe="1D", depth="basic"):
    return client.post("/v1/analyses", headers={"Idempotency-Key": key}, json={"symbol": "AAPL", "timeframe": timeframe, "depth": depth})


def test_free_limits_come_from_the_shared_file() -> None:
    plan = plan_for("free")
    assert (plan.credits, plan.watchlist, plan.history_days, plan.copilot_messages) == (5, 10, 30, 3)
    assert plan.timeframes == ("1D",) and plan.depths == ("basic", "deep") and plan.ai_note
    assert (FREE_PLAN["credits_per_period"], FREE_PLAN["max_watchlist"], FREE_PLAN["history_months"]) == (5, 10, 1)
    assert plan_for("something-else").key == "free"
    assert (plan_for("pro").credits, plan_for("pro").watchlist) == (60, 100)


def test_free_runs_basic_and_deep_on_daily_only_with_the_ai_note(free: TestClient, monkeypatch) -> None:
    narrated: list[str] = []
    monkeypatch.setattr(router, "generate_narrative", lambda report: narrated.append(report["depth"]) or generate_narrative(report))
    assert _run(free, "f-4h", timeframe="4H").json()["detail"]["code"] == "timeframe_not_entitled"
    assert _run(free, "f-adv", depth="advanced").json()["detail"]["code"] == "depth_not_entitled"
    assert _run(free, "f-basic").status_code == 201
    assert _run(free, "f-deep", depth="deep").status_code == 201
    assert narrated == ["basic", "deep"]
    me = free.get("/v1/me").json()["entitlements"]
    assert (me["timeframes"], me["depths"], me["historyDays"], me["copilotMessages"]) == (["1D"], ["basic", "deep"], 30, 3)
    assert _run(free, "f-broke", depth="deep").status_code == 402


def test_three_copilot_questions_a_month_and_refusals_are_free(free: TestClient) -> None:
    analysis = _run(free, "f-talk").json()["id"]

    def ask(question: str):
        return free.post(f"/v1/analyses/{analysis}/copilot", json={"question": question})

    assert ask("Should I buy it?").json()["intent"] == "out_of_scope"
    for _ in range(3):
        assert ask("What are the risks?").status_code == 200
    limited = ask("What are the risks?")
    assert limited.status_code == 403 and limited.json()["detail"]["code"] == "copilot_limit"
    usage = free.get("/v1/usage").json()
    assert (usage["copilotUsed"], usage["copilotLimit"]) == (3, 3)


def test_free_history_is_thirty_days_and_nothing_is_deleted(free: TestClient) -> None:
    analysis = uuid.UUID(_run(free, "f-old").json()["id"])
    with SessionLocal() as db:
        db.execute(update(Analysis).where(Analysis.id == analysis).values(updated_at=datetime.now(UTC) - timedelta(days=31)))
        db.commit()
    assert free.get("/v1/analyses").json()["items"] == []
    assert free.get(f"/v1/analyses/{analysis}").status_code == 404
    with SessionLocal() as db:
        assert db.get(Analysis, analysis) is not None
        db.get(Entitlement, USER_B).plan = "pro"
        db.commit()
    try:
        assert free.get(f"/v1/analyses/{analysis}").status_code == 200
    finally:
        with SessionLocal() as db:
            db.get(Entitlement, USER_B).plan = "free"
            db.commit()
