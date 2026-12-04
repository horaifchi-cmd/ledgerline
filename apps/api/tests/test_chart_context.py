"""The chart page and a saved report read the same engine output."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.conftest import USER_A, USER_B
from tests.helpers import signed_in

SHARED = ("price", "trend", "momentum", "volatility", "volume", "structure", "levels", "range")


@pytest.mark.parametrize("symbol", ["NVDA", "AAPL"])
@pytest.mark.parametrize("timeframe", ["1D", "4H", "1H", "30m", "15m"])
def test_chart_context_equals_a_deep_report(client: TestClient, symbol: str, timeframe: str) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    context = client.get(f"/v1/instruments/{symbol}/context").json()["frames"][timeframe]
    report = client.post(
        "/v1/analyses",
        headers={"Idempotency-Key": f"ctx-{symbol}-{timeframe}"},
        json={"symbol": symbol, "timeframe": timeframe, "depth": "deep"},
    ).json()["report"]
    for key in SHARED:
        assert context["facts"][key] == report["facts"][key], key
    assert context["regime"] == report["regime"]
    assert context["scenarios"] == report["scenarios"]
    assert set(context["evidenceIds"]) >= {row["id"] for row in report["evidence"] if row["id"] != "MTF-ALIGN"}
    assert len(context["ema20"]) == len(context["ema50"]) == 300
    assert context["ema20"][-1] == pytest.approx(report["facts"]["trend"]["ema20"], abs=0.006)


def test_context_needs_a_session_and_a_known_symbol_and_charges_nothing(client: TestClient) -> None:
    assert client.get("/v1/instruments/NVDA/context").status_code == 401
    signed_in(client, USER_B, "b@test.ledgerline.local", plan="free")
    before = client.get("/v1/usage").json()["creditsUsed"]
    assert client.get("/v1/instruments/NVDA/context").status_code == 200
    assert client.get("/v1/instruments/NOPE/context").status_code == 404
    assert client.get("/v1/usage").json()["creditsUsed"] == before
