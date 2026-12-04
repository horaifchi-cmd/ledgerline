"""Test environment. Real PostgreSQL, no mocked SQL.

CI provides a service database; locally the checked-in demo database is used.
The database URL is read before app modules import their settings.
"""

from __future__ import annotations

import os

os.environ.setdefault(
    "DATABASE_URL",
    os.environ.get(
        "TEST_DATABASE_URL",
        "postgresql+psycopg://postgres@127.0.0.1:55432/ledgerline",
    ),
)
os.environ.setdefault(
    "SESSION_SECRET",
    "test-only-session-secret-which-is-long-enough-000000",
)

# The suite never reaches a vendor, whatever the shell has configured. The live
# smoke test opts back in explicitly.
os.environ["AI_PROVIDER"] = "none"
os.environ.pop("AI_MONTHLY_BUDGET_USD", None)
os.environ.pop("AI_FREE_TIER", None)
os.environ.pop("AI_MONTHLY_REQUEST_LIMIT", None)
# Sign-in tests run against these local defaults, not a developer's .env.
os.environ.update({"APP_URL": "http://127.0.0.1:3000", "EMAIL_PROVIDER": "console", "DEMO_MODE": "false"})
os.environ.pop("OAUTH_REDIRECT_URL", None)

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, text

from app.db import SessionLocal
from app.models import (
    Analysis,
    AuditLog,
    Entitlement,
    Note,
    Profile,
    UsageLedger,
    UsageReservation,
    User,
)
from app.repositories import bars as bars_repo
from app.repositories.instruments import invalidate
from app.routers.account import profile_bucket
from app.routers.analyses import analysis_bucket, context_bucket, copilot_bucket, preview_bucket
from app.routers.watchlist import watchlist_bucket
from app.routers.instruments import bars_bucket, search_bucket
from app.seed_bars import seed as seed_bars
from app.seed_universe import seed as seed_universe

USER_A = uuid.UUID("aaaaaaaa-0000-4000-8000-000000000001")
USER_B = uuid.UUID("aaaaaaaa-0000-4000-8000-000000000002")


def _create_user(user_id: uuid.UUID, email: str, plan: str = "pro", max_watchlist: int = 100, advanced: bool = False) -> None:
    with SessionLocal() as db:
        db.merge(User(id=user_id, email=email, name="Test Person", email_verified_at=None))
        db.merge(Profile(user_id=user_id, timezone="America/New_York", default_timeframe="1D", default_depth="deep", risk_per_trade=None, max_position_pct=10))
        db.merge(
            Entitlement(
                user_id=user_id,
                plan=plan,
                credits_per_period=60,
                max_watchlist=max_watchlist,
                history_months=24,
                features={"advancedDepth": advanced, "export": plan != "free"},
            )
        )
        db.commit()

def _reset_account_artifacts() -> None:
    """Test-only cleanup around the append-only ledger and RESTRICT user FK.\n\n    The production trigger still rejects every UPDATE and DELETE; this fixture
    disables triggers for one local transaction, then removes only test users.
    """
    with SessionLocal() as db:
        db.execute(text("SET LOCAL session_replication_role = replica"))
        for user_id in (USER_A, USER_B):
            db.execute(delete(UsageLedger).where(UsageLedger.user_id == user_id))
            db.execute(delete(UsageReservation).where(UsageReservation.user_id == user_id))
            db.execute(delete(Note).where(Note.user_id == user_id))
            db.execute(delete(Analysis).where(Analysis.user_id == user_id))
            db.execute(delete(AuditLog).where(AuditLog.actor_user_id == user_id))
        db.commit()


@pytest.fixture(autouse=True)
def retry_pauses(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record backoff waits instead of sleeping through them."""

    from app.narration import service

    waits: list[float] = []
    monkeypatch.setattr(service, "sleep", waits.append)
    return waits


@pytest.fixture(scope="session", autouse=True)
def accounts() -> None:
    with SessionLocal() as db:
        seed_universe(db)
        seed_bars(db)
    _create_user(USER_A, "a@test.ledgerline.local")
    _create_user(USER_B, "b@test.ledgerline.local", plan="free", max_watchlist=2)
    yield
    _reset_account_artifacts()
    with SessionLocal() as db:
        for user_id in (USER_A, USER_B):
            row = db.get(User, user_id)
            if row is not None:
                db.delete(row)
        db.commit()


@pytest.fixture(autouse=True)
def clean_limits_and_cache() -> None:
    invalidate()
    bars_repo.invalidate()
    profile_bucket.reset()
    watchlist_bucket.reset()
    search_bucket.reset()
    bars_bucket.reset()
    analysis_bucket.reset()
    preview_bucket.reset()
    copilot_bucket.reset()
    context_bucket.reset()
    _reset_account_artifacts()
    yield


@pytest.fixture()
def client() -> TestClient:
    from app.main import app

    return TestClient(app)


@pytest.fixture()
def api() -> TestClient:
    from app.main import app

    return TestClient(app)
