"""Delete a person's account and data.

Everything tied to the person is removed. What remains is a nameless user row that
the credit ledger points at (lines cannot be deleted) and, until the month ends, a
keyed fingerprint of the address so free credits cannot be reset by re-joining.
"""

from __future__ import annotations

import hashlib
import hmac
import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..config import settings
from ..models import (
    Analysis,
    AuditLog,
    DeletedAccount,
    Entitlement,
    LoginToken,
    Note,
    Profile,
    UsageLedger,
    UsageReservation,
    User,
    Watchlist,
)
from . import users
from .analyses import generation_lock

# Tables without a mapped model that also hold a person's rows.
_UNMAPPED = ("chat_threads", "sessions", "subscriptions")


def _fingerprint(email: str) -> bytes:
    return hmac.new(settings.session_secret.encode(), f"deleted:{email.lower()}".encode(), hashlib.sha256).digest()


def _month(now: datetime) -> str:
    return f"{now:%Y-%m}"


def delete_account(db: Session, user_id: uuid.UUID) -> None:
    from sqlalchemy import text

    # Waits for a report being generated, so nothing is written afterwards.
    with generation_lock(user_id):
        account = users.load_account(db, user_id)
        used = int(users.usage_summary(db, account)["creditsUsed"])
        user = db.get(User, user_id)
        email = user.email
        now = datetime.now(UTC)

        db.execute(delete(DeletedAccount).where(DeletedAccount.month < _month(now)))
        statement = insert(DeletedAccount).values(
            email_hash=_fingerprint(email), month=_month(now), credits_used=used, deleted_at=now
        )
        db.execute(
            statement.on_conflict_do_update(
                index_elements=[DeletedAccount.email_hash],
                set_={"month": statement.excluded.month, "credits_used": statement.excluded.credits_used, "deleted_at": now},
            )
        )
        db.execute(delete(Note).where(Note.user_id == user_id))
        db.execute(delete(UsageReservation).where(UsageReservation.user_id == user_id))
        # Cascades to versions, sections and evidence.
        db.execute(delete(Analysis).where(Analysis.user_id == user_id))
        db.execute(delete(Watchlist).where(Watchlist.user_id == user_id))
        for table in _UNMAPPED:
            db.execute(text(f"DELETE FROM {table} WHERE user_id = :id"), {"id": user_id})
        db.execute(delete(Profile).where(Profile.user_id == user_id))
        db.execute(delete(Entitlement).where(Entitlement.user_id == user_id))
        db.execute(delete(AuditLog).where(AuditLog.actor_user_id == user_id))
        db.execute(delete(LoginToken).where(LoginToken.email == email))
        user.email = f"deleted+{user_id}@deleted.invalid"
        user.name = None
        user.google_sub = None
        user.auth_provider = None
        user.email_verified_at = None
        user.last_login_at = None
        user.deleted_at = now
        db.commit()


def carry_over_usage(db: Session, user_id: uuid.UUID, email: str, allowance: int, now: datetime) -> None:
    """A returning address does not get this month's credits a second time."""

    row = db.scalar(select(DeletedAccount).where(DeletedAccount.email_hash == _fingerprint(email)))
    if row is None or row.month != _month(now):
        return
    used = min(row.credits_used, allowance)
    if used > 0:
        db.add(
            UsageLedger(
                id=uuid.uuid4(),
                user_id=user_id,
                kind="adjustment",
                credits_delta=-used,
                status="committed",
                idempotency_key=f"carried:{user_id}:{_month(now)}",
                memo="Credits already used this month",
            )
        )
