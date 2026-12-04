"""User, profile, entitlement, watchlist, and usage reads."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import (
    Analysis,
    AuditLog,
    Entitlement,
    Instrument,
    Profile,
    User,
    UsageLedger,
    Watchlist,
    WatchlistItem,
)

DEFAULT_WATCHLIST = "Default"


class NotFound(Exception):
    """Raised when a row the caller may not see does not exist."""


class LimitReached(Exception):
    def __init__(self, limit: int) -> None:
        super().__init__(f"watchlist limit of {limit} reached")
        self.limit = limit


@dataclass(frozen=True)
class Account:
    user_id: uuid.UUID
    email: str
    name: str | None
    entitlement: Entitlement
    profile: Profile
    auth_provider: str | None = None


def parse_user_id(raw: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except (ValueError, AttributeError) as exc:
        raise NotFound("user_not_found") from exc


def audit(db: Session, actor_id: uuid.UUID, action: str, target_type: str, target_id: str, metadata: dict | None = None) -> None:
    db.add(
        AuditLog(
            actor_user_id=actor_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            metadata_json=metadata or {},
        )
    )


def load_account(db: Session, user_id: uuid.UUID) -> Account:
    row = db.execute(
        select(Profile, Entitlement)
        .join(Entitlement, Entitlement.user_id == Profile.user_id)
        .where(Profile.user_id == user_id)
    ).first()
    user = db.get(User, user_id)
    if user is None or user.deleted_at is not None or row is None:
        raise NotFound("user_not_found")
    profile, entitlement = row
    return Account(
        user_id=user.id,
        email=user.email,
        name=user.name,
        entitlement=entitlement,
        profile=profile,
        auth_provider=user.auth_provider,
    )


def get_or_create_default_watchlist(db: Session, user_id: uuid.UUID, *, create: bool = False) -> Watchlist | None:
    watchlist = db.scalar(
        select(Watchlist).where(Watchlist.user_id == user_id).order_by(Watchlist.created_at, Watchlist.id).limit(1)
    )
    if watchlist is None and create:
        watchlist = Watchlist(user_id=user_id, name=DEFAULT_WATCHLIST)
        db.add(watchlist)
        db.flush()
    return watchlist


def watchlist_items(watchlist: Watchlist) -> list[tuple[WatchlistItem, Instrument]]:
    rows = sorted(watchlist.items, key=lambda item: (item.position, item.instrument_id))
    return [(item, item.instrument) for item in rows]


def count_items(watchlist: Watchlist) -> int:
    return len(watchlist.items)


def usage_summary(db: Session, account: Account) -> dict[str, object]:
    period_start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    consumed = (
        db.scalar(
            select(func.coalesce(func.sum(-UsageLedger.credits_delta), 0)).where(
                UsageLedger.user_id == account.user_id,
                UsageLedger.created_at >= period_start,
                UsageLedger.status == "committed",
                UsageLedger.credits_delta < 0,
            )
        )
        or 0
    )
    runs = (
        db.scalar(
            select(func.count(Analysis.id)).where(
                Analysis.user_id == account.user_id,
                Analysis.created_at >= period_start,
                Analysis.status.in_(("succeeded", "running", "queued")),
            )
        )
        or 0
    )
    # Top-ups are positive adjustment lines. Monthly grant lines only record the
    # plan's own allowance, so they are not added a second time.
    adjusted = (
        db.scalar(
            select(func.coalesce(func.sum(UsageLedger.credits_delta), 0)).where(
                UsageLedger.user_id == account.user_id,
                UsageLedger.created_at >= period_start,
                UsageLedger.status == "committed",
                UsageLedger.kind == "adjustment",
                UsageLedger.credits_delta > 0,
            )
        )
        or 0
    )
    total = account.entitlement.credits_per_period + int(adjusted)
    committed_int = int(consumed)
    return {
        "plan": account.entitlement.plan,
        "creditsTotal": total,
        "creditsUsed": committed_int,
        "creditsRemaining": max(total - committed_int, 0),
        "analysesThisMonth": int(runs),
        "resetAt": _next_month(period_start).isoformat(),
    }


def _next_month(moment: datetime) -> datetime:
    year, month = (moment.year + 1, 1) if moment.month == 12 else (moment.year, moment.month + 1)
    return moment.replace(year=year, month=month)


def recent_analyses(db: Session, user_id: uuid.UUID, limit: int = 20) -> list[Analysis]:
    return list(
        db.scalars(
            select(Analysis)
            .where(Analysis.user_id == user_id)
            .order_by(Analysis.created_at.desc())
            .limit(limit)
        ).all()
    )
