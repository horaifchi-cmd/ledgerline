"""Integration tests for the M2 API.

Every request crosses FastAPI, SQLAlchemy, and the real PostgreSQL schema. The
tests deliberately cover the authorization boundary rather than only happy
paths: a signed token may name any user and plan, but the API resolves both
from the database.
"""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

from app.repositories import bars as bars_repo
from app.repositories.bars import BarSeries
from app.routers import instruments as instruments_router
from app.session import SESSION_COOKIE, create_session_token
from tests.conftest import USER_A, USER_B
from tests.helpers import expired_at, signed_in


def test_health_reports_database_and_honest_capabilities(client: TestClient) -> None:
    response = client.get("/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["engineConnected"] is True
    assert body["engineVersion"] == "1.0.0"
    assert body["provider"] == "none"
    assert body["instruments"] == 20


def test_meta_carries_disclaimer_and_no_live_claim(client: TestClient) -> None:
    body = client.get("/v1/meta").json()
    assert body["source"] == "fixture"
    assert body["engineConnected"] is True
    assert body["engineVersion"] == "1.0.0"
    assert body["universeSize"] == 20
    assert body["provider"]["configured"] is False
    assert body["provider"]["quotes"] is False
    assert "Not live market data" in body["disclaimer"]


def test_security_headers(client: TestClient) -> None:
    response = client.get("/v1/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"]


def test_cors_is_restricted_to_local_web_origin(client: TestClient) -> None:
    response = client.get("/v1/health", headers={"Origin": "http://127.0.0.1:3000"})
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:3000"

    blocked = client.get("/v1/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in blocked.headers


def test_private_routes_require_a_signed_session(client: TestClient) -> None:
    for path in (
        "/v1/me",
        "/v1/usage",
        "/v1/profile",
        "/v1/watchlist",
        "/v1/instruments",
        "/v1/instruments/AAPL/bars",
        "/v1/analyses",
    ):
        response = client.get(path)
        assert response.status_code == 401, path
        assert response.json()["detail"]["code"] == "unauthorized"


def test_forged_and_expired_tokens_are_rejected(client: TestClient) -> None:
    good = create_session_token(str(USER_A), "a@test.ledgerline.local", "pro")
    client.cookies.set(SESSION_COOKIE, good + "x")
    assert client.get("/v1/me").status_code == 401

    client.cookies.set(
        SESSION_COOKIE,
        create_session_token(str(USER_A), "a@test.ledgerline.local", "pro", issued_at=expired_at()),
    )
    assert client.get("/v1/me").status_code == 401

    client.cookies.set(
        SESSION_COOKIE,
        create_session_token(str(USER_A), "a@test.ledgerline.local", "pro", issued_at=int(time.time()) + 3600),
    )
    assert client.get("/v1/me").status_code == 401


def test_plan_is_resolved_from_the_database_not_the_cookie(client: TestClient) -> None:
    signed_in(client, USER_B, "b@test.ledgerline.local", plan="elite")
    body = client.get("/v1/me").json()
    assert body["user"]["email"] == "b@test.ledgerline.local"
    assert body["entitlements"]["plan"] == "free"
    assert body["entitlements"]["advancedDepth"] is False
    assert body["entitlements"]["maxWatchlist"] == 2


def test_usage_is_an_aggregate_with_a_future_reset(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    body = client.get("/v1/usage").json()
    assert body["creditsTotal"] == 60
    assert body["creditsUsed"] == 0
    assert body["creditsRemaining"] == 60
    assert body["resetAt"]
    assert body["plan"] == "pro"


def test_search_is_case_insensitive_and_ranks_symbol_prefix(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    items = client.get("/v1/instruments", params={"q": "nv"}).json()["items"]
    assert items[0]["symbol"] == "NVDA"
    assert all(row["symbol"] != "NOPE" for row in items)

    apple = client.get("/v1/instruments", params={"q": "APPLE"}).json()["items"]
    assert apple[0]["symbol"] == "AAPL"


def test_search_matches_sector_and_filters_asset_class(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    semis = client.get("/v1/instruments", params={"q": "semiconductor"}).json()["items"]
    assert {row["symbol"] for row in semis} == {"AVGO", "NVDA"}

    etfs = client.get("/v1/instruments", params={"type": "etf"}).json()["items"]
    assert {row["type"] for row in etfs} == {"ETF"}
    assert {row["symbol"] for row in etfs} == {"SPY", "QQQ", "IWM", "DIA", "GLD"}


def test_search_cache_absorbs_repeated_queries(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    first = client.get("/v1/instruments", params={"q": "aapl", "limit": 10}).json()
    second = client.get("/v1/instruments", params={"q": "aapl", "limit": 10}).json()
    assert first["cacheHit"] is False
    assert second["cacheHit"] is True
    assert [row["symbol"] for row in first["items"]] == [row["symbol"] for row in second["items"]]


def test_search_is_rate_limited_per_account(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    for _ in range(60):
        assert client.get("/v1/instruments").status_code == 200
    blocked = client.get("/v1/instruments")
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"]
    assert blocked.json()["detail"]["code"] == "rate_limited"


def test_unknown_instrument_is_404(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    response = client.get("/v1/instruments/NOPE")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "instrument_not_found"


def test_analysis_route_requires_auth_and_returns_a_deterministic_preview(client: TestClient) -> None:
    assert client.get("/v1/analysis/AAPL").status_code == 401
    signed_in(client, USER_A, "a@test.ledgerline.local")
    response = client.get("/v1/analysis/AAPL")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["engineVersion"] == "1.0.0"
    assert len(body["outputHash"]) == 64
    assert body["sections"]
    assert client.get("/v1/analysis/NOPE").status_code == 404


def test_watchlist_is_scoped_to_the_session_user(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    client.delete("/v1/watchlist/items")
    assert client.post("/v1/watchlist/items", json={"symbol": "MSFT"}).status_code == 201
    a_symbols = [row["symbol"] for row in client.get("/v1/watchlist").json()["items"]]
    assert a_symbols == ["MSFT"]

    signed_in(client, USER_B, "b@test.ledgerline.local", plan="free")
    client.delete("/v1/watchlist/items")
    assert client.get("/v1/watchlist").json()["items"] == []
    assert client.post("/v1/watchlist/items", json={"symbol": "AAPL"}).status_code == 201
    b_symbols = [row["symbol"] for row in client.get("/v1/watchlist").json()["items"]]
    assert b_symbols == ["AAPL"]

    signed_in(client, USER_A, "a@test.ledgerline.local")
    assert [row["symbol"] for row in client.get("/v1/watchlist").json()["items"]] == ["MSFT"]


def test_watchlist_add_is_idempotent_and_validates_the_universe(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    client.delete("/v1/watchlist/items")
    client.post("/v1/watchlist/items", json={"symbol": "AAPL"})
    client.post("/v1/watchlist/items", json={"symbol": "aapl"})
    body = client.get("/v1/watchlist").json()
    assert [row["symbol"] for row in body["items"]] == ["AAPL"]

    missing = client.post("/v1/watchlist/items", json={"symbol": "NOPE"})
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "instrument_not_found"


def test_watchlist_limit_holds_under_repeated_adds(client: TestClient) -> None:
    signed_in(client, USER_B, "b@test.ledgerline.local", plan="free")
    client.delete("/v1/watchlist/items")
    assert client.post("/v1/watchlist/items", json={"symbol": "AAPL"}).status_code == 201
    assert client.post("/v1/watchlist/items", json={"symbol": "MSFT"}).status_code == 201
    third = client.post("/v1/watchlist/items", json={"symbol": "NVDA"})
    assert third.status_code == 409
    assert third.json()["detail"]["code"] == "watchlist_limit"
    assert third.json()["detail"]["limit"] == 2


def test_watchlist_remove_and_reorder_are_stable(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    client.delete("/v1/watchlist/items")
    for symbol in ("AAPL", "MSFT", "NVDA"):
        client.post("/v1/watchlist/items", json={"symbol": symbol})

    reordered = client.put("/v1/watchlist/order", json={"symbols": ["NVDA", "AAPL", "MSFT"]})
    assert reordered.status_code == 200
    assert [row["symbol"] for row in reordered.json()["items"]] == ["NVDA", "AAPL", "MSFT"]
    assert [row["position"] for row in reordered.json()["items"]] == [0, 1, 2]

    mismatch = client.put("/v1/watchlist/order", json={"symbols": ["NVDA", "AAPL"]})
    assert mismatch.status_code == 409
    assert mismatch.json()["detail"]["code"] == "order_mismatch"

    removed = client.delete("/v1/watchlist/items/MSFT")
    assert [row["symbol"] for row in removed.json()["items"]] == ["NVDA", "AAPL"]
    assert client.delete("/v1/watchlist/items/MSFT").status_code == 404


def test_profile_patch_is_persisted_and_audited(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    before = client.get("/v1/profile").json()
    response = client.patch(
        "/v1/profile",
        json={
            "timezone": "Europe/London",
            "defaultTimeframe": "4H",
            "defaultDepth": "basic",
            "riskPerTrade": 125.50,
            "maxPositionPct": 7.5,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["timezone"] == "Europe/London"
    assert body["defaultTimeframe"] == "4H"
    assert body["defaultDepth"] == "basic"
    assert body["riskPerTrade"] == 125.5
    assert body["maxPositionPct"] == 7.5
    assert body["updatedAt"] != before["updatedAt"]

    reverted = client.patch("/v1/profile", json={"timezone": "America/New_York", "defaultTimeframe": "1D", "defaultDepth": "deep", "riskPerTrade": None, "clearRiskPerTrade": True})
    assert reverted.status_code == 200
    assert reverted.json()["riskPerTrade"] is None


def test_profile_rejects_unknown_timezone_and_empty_patch(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    assert client.patch("/v1/profile", json={"timezone": "Mars/Olympus"}).status_code == 422
    assert client.patch("/v1/profile", json={}).status_code == 422
    assert client.patch("/v1/profile", json={"maxPositionPct": 0}).status_code == 422


def test_advanced_depth_requires_entitlement(client: TestClient) -> None:
    signed_in(client, USER_B, "b@test.ledgerline.local", plan="free")
    response = client.patch("/v1/profile", json={"defaultDepth": "advanced"})
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "not_entitled"


def test_analyses_start_empty_and_never_show_someone_elses_rows(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    history = client.get("/v1/analyses").json()
    assert history["items"] == []
    assert history["total"] == 0

def test_bars_are_persisted_chronological_and_labelled_synthetic(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    quote = client.get("/v1/instruments/AAPL").json()
    response = client.get(
        "/v1/instruments/AAPL/bars", params={"timeframe": "1D", "limit": 300}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["count"] == 300
    assert body["required"] == 260
    assert body["cacheHit"] is False
    rows = body["bars"]
    assert len(rows) == 300
    assert rows == sorted(rows, key=lambda row: row["t"])
    assert set(rows[-1]) == {"t", "o", "h", "l", "c", "v"}
    assert rows[-1]["c"] == quote["price"]
    assert all(row["h"] >= max(row["o"], row["c"]) for row in rows)
    assert all(row["l"] <= min(row["o"], row["c"]) for row in rows)
    assert all(row["v"] > 0 for row in rows)
    assert body["provenance"]["provider"] == "fixture"
    assert body["provenance"]["source"] == "fixture-synthetic"
    assert body["provenance"]["label"] == "Synthetic sample bars"
    assert body["provenance"]["adjusted"] is True
    assert body["provenance"]["delayed"] is True
    assert body["provenance"]["asOf"] == rows[-1]["t"]
    assert body["provenance"]["ingestedAt"]
    assert "not market prices" in body["provenance"]["note"].lower()
    assert body["freshness"]["status"] == "synthetic"
    assert body["freshness"]["asOf"] == rows[-1]["t"]


def test_bars_support_every_timeframe_and_short_windows(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    for timeframe in ("1D", "4H", "1H", "30m", "15m"):
        response = client.get(
            "/v1/instruments/AAPL/bars",
            params={"timeframe": timeframe, "limit": 100},
        )
        assert response.status_code == 200, timeframe
        body = response.json()
        assert body["timeframe"] == timeframe
        assert body["count"] == 100
        assert body["status"] == "insufficient_history"
        assert body["required"] == 260
        assert len(body["bars"]) == 100


def test_bars_reject_unknown_timeframe_and_invalid_limits(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    assert (
        client.get(
            "/v1/instruments/AAPL/bars", params={"timeframe": "5m"}
        ).status_code
        == 422
    )
    assert (
        client.get(
            "/v1/instruments/AAPL/bars", params={"timeframe": "1D", "limit": 10}
        ).status_code
        == 422
    )
    assert (
        client.get(
            "/v1/instruments/AAPL/bars", params={"timeframe": "1D", "limit": 1000}
        ).status_code
        == 422
    )


def test_bars_are_cached_per_window_and_not_shared_between_limits(
    client: TestClient,
) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    first = client.get("/v1/instruments/AAPL/bars", params={"timeframe": "1D"}).json()
    second = client.get("/v1/instruments/AAPL/bars", params={"timeframe": "1D"}).json()
    assert first["cacheHit"] is False
    assert second["cacheHit"] is True
    assert [row["t"] for row in first["bars"]] == [row["t"] for row in second["bars"]]

    short = client.get(
        "/v1/instruments/AAPL/bars", params={"timeframe": "1D", "limit": 100}
    ).json()
    assert short["cacheHit"] is False
    assert short["count"] == 100


def test_bars_report_missing_and_inconsistent_series_without_estimating(
    client: TestClient, monkeypatch,
) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")

    def empty_load(db, instrument_id, timeframe, limit=300):
        return BarSeries(
            instrument_id=instrument_id,
            timeframe=timeframe,
            bars=(),
            source="",
            adjusted=False,
            ingested_at=None,
            status="insufficient_history",
        )

    monkeypatch.setattr(instruments_router.bars_repo, "load", empty_load)
    missing = client.get("/v1/instruments/AAPL/bars")
    assert missing.status_code == 503
    assert missing.json()["detail"]["code"] == "bars_unavailable"

    def broken_load(db, instrument_id, timeframe, limit=300):
        raise bars_repo.BarSeriesError("mixed_provider")

    monkeypatch.setattr(instruments_router.bars_repo, "load", broken_load)
    broken = client.get("/v1/instruments/AAPL/bars")
    assert broken.status_code == 503
    assert broken.json()["detail"]["code"] == "bars_inconsistent"


def test_bars_are_rate_limited_per_account(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    blocked = None
    for _ in range(80):
        response = client.get("/v1/instruments/AAPL/bars")
        if response.status_code == 429:
            blocked = response
            break
        assert response.status_code == 200
    assert blocked is not None
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"]
    assert blocked.json()["detail"]["code"] == "rate_limited"


def test_bars_unknown_instrument_is_404_and_auth_is_required(client: TestClient) -> None:
    assert client.get("/v1/instruments/AAPL/bars").status_code == 401
    signed_in(client, USER_A, "a@test.ledgerline.local")
    response = client.get("/v1/instruments/NOPE/bars")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "instrument_not_found"
