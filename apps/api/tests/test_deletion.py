"""Deleting an account removes the person's data and nothing else."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.db import SessionLocal
from app.models import DeletedAccount, UsageLedger, User
from app.session import SESSION_COOKIE
from tests.conftest import USER_A
from tests.helpers import signed_in
from tests.test_auth import DOMAIN, _sign_in, _wipe

EMAIL = "leaving" + DOMAIN

PERSONAL = (
    ("analyses", "user_id"), ("notes", "user_id"), ("watchlists", "user_id"), ("profiles", "user_id"),
    ("entitlements", "user_id"), ("sessions", "user_id"), ("subscriptions", "user_id"), ("chat_threads", "user_id"),
    ("usage_reservations", "user_id"), ("audit_logs", "actor_user_id"),
)


@pytest.fixture(autouse=True)
def clean():
    def wipe() -> None:
        with SessionLocal() as db:
            db.execute(text("DELETE FROM deleted_accounts"))
            db.execute(text("SET LOCAL session_replication_role = replica"))
            db.execute(text("DELETE FROM usage_ledger WHERE user_id IN (SELECT id FROM users WHERE email LIKE 'deleted+%')"))
            db.execute(text("DELETE FROM users WHERE email LIKE 'deleted+%'"))
            db.commit()
        _wipe()

    wipe()
    yield
    wipe()


@pytest.fixture()
def web() -> TestClient:
    from app.main import app

    return TestClient(app)


def _account(web: TestClient, capsys) -> uuid.UUID:
    assert _sign_in(web, capsys, EMAIL).status_code == 200
    return uuid.UUID(web.get("/v1/me").json()["user"]["id"])


def _use(web: TestClient) -> None:
    web.post("/v1/watchlist/items", json={"symbol": "AAPL"})
    made = web.post("/v1/analyses", headers={"Idempotency-Key": "mine"}, json={"symbol": "AAPL", "timeframe": "1D", "depth": "deep"})
    assert made.status_code == 201, made.text
    assert web.post(f"/v1/analyses/{made.json()['id']}/notes", json={"body": "private thought"}).status_code == 201
    web.post(f"/v1/analyses/{made.json()['id']}/copilot", json={"question": "What are the risks?"})


def _delete(web: TestClient, confirm: str):
    return web.request("DELETE", "/v1/me", json={"confirm": confirm})


def test_deletion_removes_the_persons_data_and_ends_the_session(web: TestClient, capsys) -> None:
    user_id = _account(web, capsys)
    _use(web)
    other = signed_in(TestClient(web.app), USER_A, "a@test.ledgerline.local")
    other.post("/v1/analyses", headers={"Idempotency-Key": "theirs"}, json={"symbol": "MSFT", "timeframe": "1D", "depth": "basic"})
    stolen = web.cookies.get(SESSION_COOKIE)

    assert _delete(web, "someone-else@example.com").status_code == 422
    done = _delete(web, EMAIL.upper())
    assert done.status_code == 200, done.text
    assert f'{SESSION_COOKIE}=""' in done.headers["set-cookie"]

    web.cookies.set(SESSION_COOKIE, stolen)
    assert web.get("/v1/me").status_code == 401
    with SessionLocal() as db:
        for table, column in PERSONAL:
            assert db.execute(text(f"SELECT count(*) FROM {table} WHERE {column} = :id"), {"id": user_id}).scalar() == 0, table
        assert db.execute(text("SELECT count(*) FROM login_tokens WHERE email = :e"), {"e": EMAIL}).scalar() == 0
        row = db.get(User, user_id)
        assert row.email.startswith("deleted+") and row.name is None and row.google_sub is None and row.deleted_at
        lines = db.scalars(select(UsageLedger).where(UsageLedger.user_id == user_id)).all()
        assert sorted(line.credits_delta for line in lines) == [-3, 5], "history stays, without the person"
        assert all(line.analysis_id is None for line in lines)
        fingerprint = db.scalar(select(DeletedAccount))
        assert fingerprint.credits_used == 3 and EMAIL.encode() not in bytes(fingerprint.email_hash)
    assert other.get("/v1/analyses").json()["total"] >= 1


def test_rejoining_does_not_reset_the_months_credits(web: TestClient, capsys) -> None:
    first = _account(web, capsys)
    _use(web)
    _delete(web, EMAIL)
    web.cookies.clear()
    again = _account(web, capsys)
    assert again != first
    assert web.get("/v1/usage").json()["creditsRemaining"] == 2
    assert web.get("/v1/analyses").json()["total"] == 0


def test_the_demo_account_cannot_be_deleted(web: TestClient, monkeypatch) -> None:
    from dataclasses import replace

    from app import dependencies
    from app.config import settings

    monkeypatch.setattr(dependencies, "settings", replace(settings, demo_mode=True))
    with SessionLocal() as db:
        db.execute(text("UPDATE users SET auth_provider='demo' WHERE id='00000000-0000-4000-8000-000000000001'"))
        db.commit()
    signed_in(web, uuid.UUID("00000000-0000-4000-8000-000000000001"), "demo@ledgerline.local")
    refused = _delete(web, "demo@ledgerline.local")
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "demo_account"


def test_ledger_lines_still_cannot_be_changed_or_removed(web: TestClient, capsys) -> None:
    user_id = _account(web, capsys)
    _use(web)
    for statement in (
        "UPDATE usage_ledger SET credits_delta = 99 WHERE user_id = :id",
        "UPDATE usage_ledger SET analysis_id = NULL, credits_delta = 99 WHERE user_id = :id AND analysis_id IS NOT NULL",
        "UPDATE usage_ledger SET memo = 'x' WHERE user_id = :id",
        "DELETE FROM usage_ledger WHERE user_id = :id",
    ):
        with SessionLocal() as db, pytest.raises(DBAPIError, match="append-only"):
            db.execute(text(statement), {"id": user_id})
