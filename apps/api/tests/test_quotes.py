"""One quote everywhere: search, instrument, watchlist, and the daily report."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.conftest import USER_A
from tests.helpers import signed_in


def _quote(row: dict) -> tuple:
    return row["price"], row["changePct"], row["previousClose"], row["avgVolume"]


@pytest.mark.parametrize("symbol", ["NVDA", "AAPL", "SPY"])
def test_every_screen_reads_the_same_quote(client: TestClient, symbol: str) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    single = client.get(f"/v1/instruments/{symbol}").json()
    searched = next(row for row in client.get("/v1/instruments", params={"q": symbol}).json()["items"] if row["symbol"] == symbol)
    assert client.post("/v1/watchlist/items", json={"symbol": symbol}).status_code == 201
    watched = next(row for row in client.get("/v1/watchlist").json()["items"] if row["symbol"] == symbol)
    assert _quote(single) == _quote(searched) == _quote(watched)

    report = client.post(
        "/v1/analyses", headers={"Idempotency-Key": f"q-{symbol}"}, json={"symbol": symbol, "timeframe": "1D", "depth": "deep"}
    ).json()["report"]
    price = report["facts"]["price"]
    assert (price["last"], price["changePct"], price["prevClose"]) == _quote(single)[:3]

    bars = client.get(f"/v1/instruments/{symbol}/bars", params={"timeframe": "1D", "limit": 30}).json()["bars"]
    last, previous = bars[-1]["c"], bars[-2]["c"]
    assert single["price"] == round(last, 2)
    assert single["changePct"] == round((last - previous) / previous * 100, 2)
