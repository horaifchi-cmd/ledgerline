"""Sign-in persistence: tokens, first-login account creation, monthly grant."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Entitlement, LoginToken, Profile, UsageLedger, User
from . import users

PER_EMAIL_PER_HOUR = 5
PER_IP_PER_HOUR = 20
MAX_CODE_ATTEMPTS = 5

FREE_PLAN = {
    "plan": "free",
    "credits_per_period": 5,
    "max_watchlist": 10,
    "history_months": 1,
    "features": {"advancedDepth": False, "export": False, "copilotMessages": 0},
}


class RateLimited(Exception):
    pass


class AccountUnavailable(Exception):
    """The address belongs to an account that may not sign in this way."""


def _hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def _code_hash(email: str, code: str) -> bytes:
    # Six digits are guessable from a plain hash, so this one is keyed.
    return hmac.new(settings.session_secret.encode(), f"login-code:{email}:{code}".encode(), hashlib.sha256).digest()


def issue_token(db: Session, email: str, ip: str, ttl_minutes: int) -> tuple[str, str]:
    """Return (link token, 6-digit code) for one single-use sign-in."""
    # Serialise count-then-insert so parallel requests cannot slip past a limit.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('ledgerline:magic-link'))"))
    since = datetime.now(UTC) - timedelta(hours=1)

    def count(column, value) -> int:
        return int(db.scalar(select(func.count(LoginToken.id)).where(column == value, LoginToken.created_at > since)) or 0)

    if count(LoginToken.email, email) >= PER_EMAIL_PER_HOUR or count(LoginToken.ip, ip) >= PER_IP_PER_HOUR:
        db.rollback()
        raise RateLimited
    token = secrets.token_urlsafe(32)
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(
        LoginToken(
            token_hash=_hash(token),
            code_hash=_code_hash(email, code),
            email=email,
            ip=ip,
            expires_at=datetime.now(UTC) + timedelta(minutes=ttl_minutes),
        )
    )
    db.commit()
    return token, code


def consume_token(db: Session, token: str) -> str | None:
    """Spend a token exactly once and return its address, or None."""

    now = datetime.now(UTC)
    email = db.scalar(
        update(LoginToken)
        .where(LoginToken.token_hash == _hash(token), LoginToken.used_at.is_(None), LoginToken.expires_at > now)
        .values(used_at=now)
        .returning(LoginToken.email)
    )
    db.commit()
    return email


def consume_code(db: Session, email: str, code: str) -> bool:
    """Check a code against the newest request for this address, once."""

    now = datetime.now(UTC)
    row = db.scalar(
        select(LoginToken)
        .where(LoginToken.email == email)
        .order_by(LoginToken.created_at.desc(), LoginToken.id.desc())
        .limit(1)
        .with_for_update()
    )
    if row is None or row.used_at is not None or row.expires_at <= now or row.attempts >= MAX_CODE_ATTEMPTS:
        db.rollback()
        return False
    matches = hmac.compare_digest(bytes(row.code_hash or b""), _code_hash(email, code))
    if matches:
        row.used_at = now
    else:
        row.attempts += 1
    db.commit()
    return matches


def sign_in(db: Session, *, email: str, provider: str, google_sub: str | None = None, name: str | None = None) -> tuple[User, str]:
    """Find or create the account for a verified address. Returns (user, plan)."""

    email = email.strip().lower()
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": f"ledgerline:user:{email}"})
    user = None
    if google_sub:
        user = db.scalar(select(User).where(User.google_sub == google_sub))
    if user is None:
        user = db.scalar(select(User).where(User.email == email))
        if user is not None and google_sub:
            if user.google_sub and user.google_sub != google_sub:
                raise AccountUnavailable
    if user is not None and (user.deleted_at is not None or user.auth_provider == "demo"):
        raise AccountUnavailable
    now = datetime.now(UTC)
    if user is None:
        user = User(id=uuid.uuid4(), email=email, name=name, auth_provider=provider)
        db.add(user)
        db.flush()
        db.add(Profile(user_id=user.id, timezone="America/New_York", default_timeframe="1D", default_depth="basic", max_position_pct=10))
        db.add(Entitlement(user_id=user.id, **FREE_PLAN))
        users.audit(db, user.id, "account.created", "user", str(user.id), {"provider": provider})
    if google_sub:
        user.google_sub = google_sub
    user.auth_provider = provider
    user.email_verified_at = user.email_verified_at or now
    user.last_login_at = now
    user.name = user.name or name
    db.flush()
    entitlement = db.get(Entitlement, user.id)
    if entitlement is None:
        raise AccountUnavailable
    grant_credits(db, user.id, entitlement.credits_per_period, now)
    plan = entitlement.plan
    db.commit()
    return user, plan


def grant_credits(db: Session, user_id: uuid.UUID, credits: int, now: datetime) -> None:
    """Record this month's grant as a ledger line, at most once per month."""

    if credits <= 0:
        return
    db.execute(
        insert(UsageLedger)
        .values(
            id=uuid.uuid4(),
            user_id=user_id,
            kind="grant",
            credits_delta=credits,
            status="committed",
            idempotency_key=f"grant:{user_id}:{now:%Y-%m}",
            memo=f"Monthly credit grant {now:%Y-%m}",
        )
        .on_conflict_do_nothing(index_elements=[UsageLedger.idempotency_key])
    )
