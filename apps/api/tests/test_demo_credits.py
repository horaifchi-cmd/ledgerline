"""A top-up is a new ledger line that raises the balance, locally only."""

from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db import SessionLocal
from app.models import UsageLedger
from app.tools.grant_demo_credits import grant_demo_credits
from app.tools.narrate_version import Refused
from tests.conftest import USER_A
from tests.helpers import signed_in

LOCAL = replace(settings, app_url="http://127.0.0.1:3000")


def test_top_up_adds_one_line_and_raises_the_balance(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    run = client.post("/v1/analyses", headers={"Idempotency-Key": "spend"}, json={"symbol": "AAPL", "timeframe": "1D", "depth": "deep"})
    assert run.status_code == 201
    before = client.get("/v1/usage").json()
    with SessionLocal() as db:
        assert grant_demo_credits(db, 60, settings=LOCAL, user_id=USER_A) is True
    with SessionLocal() as db:
        assert grant_demo_credits(db, 60, settings=LOCAL, user_id=USER_A) is False
        lines = db.query(UsageLedger).filter(UsageLedger.user_id == USER_A).all()
        assert sorted((row.kind, row.credits_delta) for row in lines) == [("adjustment", 60), ("consume", -3)]
    after = client.get("/v1/usage").json()
    assert after["creditsRemaining"] == before["creditsRemaining"] + 60
    assert after["creditsTotal"] == before["creditsTotal"] + 60
    assert after["creditsUsed"] == 3


@pytest.mark.parametrize("config,credits", [(replace(settings, app_url="https://app.example"), 60), (LOCAL, 0), (LOCAL, 100_000)])
def test_top_up_is_refused(config, credits: int) -> None:
    with SessionLocal() as db, pytest.raises(Refused):
        grant_demo_credits(db, credits, settings=config, user_id=USER_A)
