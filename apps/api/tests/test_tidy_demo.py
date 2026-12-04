"""Duplicate demo reports move to the trash; the newest and noted ones stay."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.tools.tidy_demo import tidy
from tests.conftest import USER_A
from tests.helpers import signed_in


def test_only_extra_copies_move_and_they_can_be_restored(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")

    def run(key: str, symbol: str = "AAPL") -> str:
        body = {"symbol": symbol, "timeframe": "1D", "depth": "basic"}
        return client.post("/v1/analyses", headers={"Idempotency-Key": key}, json=body).json()["id"]

    noted, older, newest, other = run("a"), run("b"), run("c"), run("d", "MSFT")
    client.post(f"/v1/analyses/{noted}/notes", json={"body": "keep this one"})
    client.patch(f"/v1/analyses/{newest}", json={"title": "latest"})
    with SessionLocal() as db:
        assert tidy(db, apply=False, user_id=USER_A) == 1
    with SessionLocal() as db:
        assert tidy(db, apply=True, user_id=USER_A) == 1
    listed = {row["id"] for row in client.get("/v1/analyses").json()["items"]}
    assert listed == {noted, newest, other}
    assert client.post(f"/v1/analyses/{older}/restore").status_code == 200
