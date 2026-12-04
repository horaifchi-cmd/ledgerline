"""Analysis persistence: immutable versions, evidence, and one-time credit consumption."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
import threading
import uuid
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..models import (
    Analysis,
    AnalysisEvidence,
    AnalysisSection,
    AnalysisVersion,
    AuditLog,
    Entitlement,
    Instrument,
    Note,
    UsageLedger,
    UsageReservation,
)
from ..plans import plan_for
from ..repositories import users

class InsufficientCredits(Exception):
    def __init__(self, remaining: int, required: int) -> None:
        super().__init__("insufficient_credits")
        self.remaining = remaining
        self.required = required

# Serializes the check-then-insert credit decision within this process. The
# ledger still carries a unique idempotency key, so a retry can never double-charge.
_create_lock = threading.Lock()

# One generation per user at a time, so that the replay check, the credit check,
# the paid model call and the ledger write cannot interleave. Per process; a
# multi-process deployment needs database reservations (ADR-0005).
_generation_locks: dict[uuid.UUID, threading.Lock] = {}
_generation_locks_guard = threading.Lock()


def generation_lock(user_id: uuid.UUID) -> threading.Lock:
    with _generation_locks_guard:
        return _generation_locks.setdefault(user_id, threading.Lock())


def require_credits(db: Session, user_id: uuid.UUID, cost: int) -> None:
    account = users.load_account(db, user_id)
    remaining = int(users.usage_summary(db, account)["creditsRemaining"])
    if remaining < cost:
        raise InsufficientCredits(remaining=remaining, required=cost)


@dataclass(frozen=True)
class StoredAnalysis:
    analysis: Analysis
    version: AnalysisVersion
    sections: list[AnalysisSection]
    evidence: list[AnalysisEvidence]
    credits_charged: int
    versions: list[AnalysisVersion]
    notes: list[Note]
    idempotent_replay: bool
    version_counts: dict[uuid.UUID, tuple[int, int]] = field(default_factory=dict)

@dataclass(frozen=True)
class AnalysisBundle:
    input_hash: str
    fact_bundle: dict[str, Any]
    report: dict[str, Any]
    engine_version: str
    method_version: str
    report_schema_version: str
    data_as_of: datetime
    status: str
    prompt_version: str | None = None
    model: str | None = None

COPILOT_ACTION = "copilot.answered"


def history_cutoff(db: Session, user_id: uuid.UUID) -> datetime:
    """Reports untouched for longer than the plan's window are hidden, never deleted."""

    entitlement = db.get(Entitlement, user_id)
    return datetime.now(UTC) - timedelta(days=plan_for(entitlement.plan if entitlement else "free").history_days)


def copilot_used(db: Session, user_id: uuid.UUID) -> int:
    start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return int(
        db.scalar(
            select(func.count(AuditLog.id)).where(
                AuditLog.actor_user_id == user_id, AuditLog.action == COPILOT_ACTION, AuditLog.created_at >= start
            )
        )
        or 0
    )


def record_copilot_question(db: Session, user_id: uuid.UUID, analysis_id: uuid.UUID) -> None:
    users.audit(db, user_id, COPILOT_ACTION, "analysis", str(analysis_id), {})
    db.commit()


def get(db: Session, user_id: uuid.UUID, analysis_id: uuid.UUID) -> StoredAnalysis | None:
    analysis = db.scalar(
        select(Analysis)
        .options(joinedload(Analysis.instrument))
        .where(
            Analysis.id == analysis_id,
            Analysis.user_id == user_id,
            Analysis.deleted_at.is_(None),
            Analysis.updated_at >= history_cutoff(db, user_id),
        )
    )
    if analysis is None:
        return None
    version = db.scalar(
        select(AnalysisVersion)
        .where(AnalysisVersion.analysis_id == analysis.id)
        .order_by(AnalysisVersion.version.desc())
        .limit(1)
    )
    if version is None:
        return None
    return _load(db, analysis, version, idempotent_replay=False)

def by_idempotency(db: Session, user_id: uuid.UUID, key: str) -> StoredAnalysis | None:
    analysis = db.scalar(
        select(Analysis)
        .options(joinedload(Analysis.instrument))
        .where(Analysis.user_id == user_id, Analysis.idempotency_key == key, Analysis.deleted_at.is_(None))
    )
    if analysis is None:
        return None
    version = db.scalar(
        select(AnalysisVersion)
        .where(AnalysisVersion.analysis_id == analysis.id)
        .order_by(AnalysisVersion.version.desc())
        .limit(1)
    )
    if version is None:
        return None
    return _load(db, analysis, version, idempotent_replay=True)

def create(
    db: Session,
    *,
    user_id: uuid.UUID,
    instrument: Instrument,
    timeframe: str,
    depth: str,
    idempotency_key: str,
    cost: int,
    bundle: AnalysisBundle,
) -> StoredAnalysis:
    with _create_lock:
        replay = by_idempotency(db, user_id, idempotency_key)
        if replay is not None:
            return replay

        account = users.load_account(db, user_id)
        remaining = int(users.usage_summary(db, account)["creditsRemaining"])
        if remaining < cost:
            raise InsufficientCredits(remaining=remaining, required=cost)

        now = datetime.now(UTC)
        analysis = Analysis(
            id=uuid.uuid4(),
            user_id=user_id,
            instrument_id=instrument.id,
            title=f"{instrument.symbol} {timeframe} {depth}",
    depth=depth,
            timeframe=timeframe,
            status=bundle.status,
            data_as_of=bundle.data_as_of,
            idempotency_key=idempotency_key,
            started_at=now,
            finished_at=now,
    updated_at=now,
        )
        db.add(analysis)
        db.flush()

        version = AnalysisVersion(
            id=uuid.uuid4(),
            analysis_id=analysis.id,
            version=1,
            fact_bundle=bundle.fact_bundle,
            report=bundle.report,
            report_schema_version=bundle.report_schema_version,
            engine_version=bundle.engine_version,
            prompt_version=bundle.prompt_version,
            model=bundle.model,
            input_hash=bundle.input_hash,
            output_hash=bundle.report.get("outputHash"),
        )
        db.add(version)
        db.flush()

        sections = [
            AnalysisSection(
                id=uuid.uuid4(),
                analysis_version_id=version.id,
                key=row["key"],
                title=row["title"],
                body=row["body"],
                ordinal=index,
                evidence_ids=list(row.get("evidenceIds") or []),
            )
            for index, row in enumerate(bundle.report.get("sections") or [])
        ]
        evidence = [
            AnalysisEvidence(
                id=uuid.uuid4(),
                analysis_version_id=version.id,
                evidence_id=row["id"],
                kind=row["type"],
                payload=row.get("value") or {},
                source_ref=row.get("source"),
                as_of=_parse_time(row.get("observedAt")),
            )
            for row in bundle.report.get("evidence") or []
        ]
        db.add_all(sections)
        db.add_all(evidence)

        ledger = UsageLedger(
            id=uuid.uuid4(),
            user_id=user_id,
            analysis_id=analysis.id,
            kind="consume",
            credits_delta=-cost,
            status="committed",
            idempotency_key=f"analysis:{user_id}:{idempotency_key}",
            memo=f"Analysis {analysis.id} at {depth} depth",
        )
        db.add(ledger)
        db.flush()
        db.add(
            UsageReservation(
                id=uuid.uuid4(),
                user_id=user_id,
                idempotency_key=f"reservation:{user_id}:{idempotency_key}",
                credits=cost,
                status="committed",
                expires_at=now + timedelta(minutes=30),
                committed_ledger_id=ledger.id,
                resolved_at=now,
            )
        )
        users.audit(
            db,
            user_id,
            "analysis.created",
            "analysis",
            str(analysis.id),
            {"symbol": instrument.symbol, "timeframe": timeframe, "depth": depth, "credits": cost},
        )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            replay = by_idempotency(db, user_id, idempotency_key)
            if replay is None:
                raise
            return replay

        db.refresh(analysis)
        return StoredAnalysis(
            analysis=analysis,
            version=version,
            sections=sections,
            evidence=evidence,
            versions=[version],
    notes=[],
    credits_charged=cost,
            idempotent_replay=False,
 version_counts={version.id: (len(sections), len(evidence))},
        )

def _load(
    db: Session,
    analysis: Analysis,
    version: AnalysisVersion,
    *,
    idempotent_replay: bool,
) -> StoredAnalysis:
    sections = list(
        db.scalars(
            select(AnalysisSection)
            .where(AnalysisSection.analysis_version_id == version.id)
            .order_by(AnalysisSection.ordinal)
        ).all()
    )
    evidence = list(
        db.scalars(
            select(AnalysisEvidence)
            .where(AnalysisEvidence.analysis_version_id == version.id)
            .order_by(AnalysisEvidence.evidence_id)
        ).all()
    )
    versions = list(
        db.scalars(
            select(AnalysisVersion)
            .where(AnalysisVersion.analysis_id == analysis.id)
            .order_by(AnalysisVersion.version.desc())
        ).all()
    )
    notes = list(
        db.scalars(
            select(Note)
            .join(AnalysisVersion, AnalysisVersion.id == Note.analysis_version_id)
            .where(AnalysisVersion.analysis_id == analysis.id)
            .order_by(Note.created_at.desc())
            .limit(50)
        ).all()
    )
    ledger = db.scalar(
        select(func.coalesce(func.sum(-UsageLedger.credits_delta), 0)).where(
            UsageLedger.analysis_id == analysis.id,
            UsageLedger.kind == "consume",
            UsageLedger.status == "committed",
        )
    )
    version_ids = [row.id for row in versions]
    section_counts = {
    version_id: int(count)
    for version_id, count in db.execute(
    select(AnalysisSection.analysis_version_id, func.count(AnalysisSection.id))
    .where(AnalysisSection.analysis_version_id.in_(version_ids))
    .group_by(AnalysisSection.analysis_version_id)
    ).all()
    } if version_ids else {}
    evidence_counts = {
    version_id: int(count)
    for version_id, count in db.execute(
    select(AnalysisEvidence.analysis_version_id, func.count(AnalysisEvidence.id))
    .where(AnalysisEvidence.analysis_version_id.in_(version_ids))
    .group_by(AnalysisEvidence.analysis_version_id)
    ).all()
    } if version_ids else {}
    version_counts = {
    row.id: (section_counts.get(row.id, 0), evidence_counts.get(row.id, 0))
    for row in versions
    }
    return StoredAnalysis(
        analysis=analysis,
        version=version,
        sections=sections,
        evidence=evidence,
        versions=versions,
        notes=notes,
        credits_charged=int(ledger or 0),
        idempotent_replay=idempotent_replay,
        version_counts=version_counts,
    )

def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.astimezone(UTC) if parsed.tzinfo else parsed.replace(tzinfo=UTC)

def display_title(analysis: Analysis) -> str:
    if analysis.title and analysis.title.strip():
        return analysis.title.strip()
    return f"{analysis.instrument.symbol} · {analysis.timeframe} · {analysis.depth}"

def get_any(db: Session, user_id: uuid.UUID, analysis_id: uuid.UUID) -> StoredAnalysis | None:
    analysis = db.scalar(
        select(Analysis)
        .options(joinedload(Analysis.instrument))
        .where(Analysis.id == analysis_id, Analysis.user_id == user_id)
    )
    if analysis is None:
        return None
    version = db.scalar(
        select(AnalysisVersion)
        .where(AnalysisVersion.analysis_id == analysis.id)
        .order_by(AnalysisVersion.version.desc())
        .limit(1)
    )
    if version is None:
        return None
    return _load(db, analysis, version, idempotent_replay=False)

def history(
    db: Session,
    user_id: uuid.UUID,
    *,
    query: str,
    symbol: str | None,
    timeframe: str | None,
    depth: str | None,
    status: str | None,
    include_deleted: bool,
    cursor_updated_at: datetime | None,
    cursor_id: uuid.UUID | None,
    limit: int,
) -> tuple[list[tuple[Analysis, int]], bool, int]:
    filters = [Analysis.user_id == user_id, Analysis.updated_at >= history_cutoff(db, user_id)]
    if query:
        pattern = f"%{query}%"
        filters.append(
            or_(
                Analysis.title.ilike(pattern),
                Instrument.symbol.ilike(pattern),
                Instrument.name.ilike(pattern),
            )
        )
    if symbol:
        filters.append(Instrument.symbol == symbol)
    if timeframe:
        filters.append(Analysis.timeframe == timeframe)
    if depth:
        filters.append(Analysis.depth == depth)
    if status:
        filters.append(Analysis.status == status)
    if not include_deleted:
        filters.append(Analysis.deleted_at.is_(None))
    count_filters = list(filters)
    if cursor_updated_at is not None and cursor_id is not None:
        filters.append(
            or_(
                Analysis.updated_at < cursor_updated_at,
                (Analysis.updated_at == cursor_updated_at) & (Analysis.id < cursor_id),
            )
        )
    latest = (
        select(AnalysisVersion.version)
        .where(AnalysisVersion.analysis_id == Analysis.id)
        .order_by(AnalysisVersion.version.desc())
        .limit(1)
        .scalar_subquery()
    )
    base = (
        select(Analysis, latest.label("latest_version"))
        .join(Instrument, Instrument.id == Analysis.instrument_id)
        .options(joinedload(Analysis.instrument))
        .where(*filters)
    )
    rows = list(
        db.execute(
            base.order_by(Analysis.updated_at.desc(), Analysis.id.desc()).limit(limit + 1)
        ).all()
    )
    total = int(
        db.scalar(
            select(func.count())
            .select_from(Analysis)
            .join(Instrument, Instrument.id == Analysis.instrument_id)
            .where(*count_filters)
        )
        or 0
    )
    return [(row[0], int(row[1] or 1)) for row in rows[:limit]], len(rows) > limit, total

def rename(db: Session, user_id: uuid.UUID, analysis_id: uuid.UUID, title: str) -> StoredAnalysis | None:
    stored = get_any(db, user_id, analysis_id)
    if stored is None or stored.analysis.deleted_at is not None:
        return None
    now = datetime.now(UTC)
    stored.analysis.title = title
    stored.analysis.updated_at = now
    users.audit(db, user_id, "analysis.renamed", "analysis", str(analysis_id), {"title": title})
    db.commit()
    return get(db, user_id, analysis_id)

def soft_delete(db: Session, user_id: uuid.UUID, analysis_id: uuid.UUID) -> StoredAnalysis | None:
    stored = get_any(db, user_id, analysis_id)
    if stored is None:
        return None
    if stored.analysis.deleted_at is None:
        now = datetime.now(UTC)
        stored.analysis.deleted_at = now
        stored.analysis.updated_at = now
        users.audit(db, user_id, "analysis.deleted", "analysis", str(analysis_id), {})
        db.commit()
    return get_any(db, user_id, analysis_id)

def restore(db: Session, user_id: uuid.UUID, analysis_id: uuid.UUID) -> StoredAnalysis | None:
    stored = get_any(db, user_id, analysis_id)
    if stored is None:
        return None
    if stored.analysis.deleted_at is not None:
        stored.analysis.deleted_at = None
        stored.analysis.updated_at = datetime.now(UTC)
        users.audit(db, user_id, "analysis.restored", "analysis", str(analysis_id), {})
        db.commit()
    return get(db, user_id, analysis_id)

def add_note(
    db: Session, user_id: uuid.UUID, analysis_id: uuid.UUID, body: str
) -> Note | None:
    stored = get(db, user_id, analysis_id)
    if stored is None:
        return None
    note = Note(
        id=uuid.uuid4(),
        user_id=user_id,
        analysis_version_id=stored.version.id,
        body=body,
    )
    db.add(note)
    db.flush()
    users.audit(
        db,
        user_id,
        "analysis.note_added",
        "analysis",
        str(analysis_id),
        {"noteId": str(note.id), "version": stored.version.version},
    )
    db.commit()
    db.refresh(note)
    return note

def _regeneration_key(user_id: uuid.UUID, analysis_id: uuid.UUID, key: str) -> str:
    return f"regen:{user_id}:{analysis_id}:{key}"


def regeneration_replay(
    db: Session, user_id: uuid.UUID, analysis_id: uuid.UUID, key: str
) -> StoredAnalysis | None:
    """The stored result of an already charged regeneration, if there is one."""

    ledger = db.scalar(
        select(UsageLedger).where(
            UsageLedger.user_id == user_id,
            UsageLedger.kind == "consume",
            UsageLedger.status == "committed",
            UsageLedger.idempotency_key == _regeneration_key(user_id, analysis_id, key),
        )
    )
    if ledger is None:
        return None
    analysis = db.get(Analysis, ledger.analysis_id)
    version = db.scalar(
        select(AnalysisVersion)
        .where(AnalysisVersion.analysis_id == ledger.analysis_id)
        .order_by(AnalysisVersion.version.desc())
        .limit(1)
    )
    if analysis is None or version is None:
        return None
    return _load(db, analysis, version, idempotent_replay=True)


def regenerate(
    db: Session,
    *,
    user_id: uuid.UUID,
    analysis_id: uuid.UUID,
    timeframe: str,
    depth: str,
    idempotency_key: str,
    cost: int,
    bundle: AnalysisBundle,
) -> StoredAnalysis | None:
    ledger_key = _regeneration_key(user_id, analysis_id, idempotency_key)
    with _create_lock:
        replay = regeneration_replay(db, user_id, analysis_id, idempotency_key)
        if replay is not None:
            return replay

        stored = get_any(db, user_id, analysis_id)
        if stored is None or stored.analysis.deleted_at is not None:
            return None
        account = users.load_account(db, user_id)
        remaining = int(users.usage_summary(db, account)["creditsRemaining"])
        if remaining < cost:
            raise InsufficientCredits(remaining=remaining, required=cost)

        now = datetime.now(UTC)
        analysis = stored.analysis
        analysis.timeframe = timeframe
        analysis.depth = depth
        analysis.status = bundle.status
        analysis.data_as_of = bundle.data_as_of
        analysis.started_at = now
        analysis.finished_at = now
        analysis.updated_at = now
        next_version = int(stored.version.version) + 1

        version = AnalysisVersion(
            id=uuid.uuid4(),
            analysis_id=analysis.id,
            version=next_version,
            fact_bundle=bundle.fact_bundle,
            report=bundle.report,
            report_schema_version=bundle.report_schema_version,
            engine_version=bundle.engine_version,
            prompt_version=bundle.prompt_version,
            model=bundle.model,
            input_hash=bundle.input_hash,
            output_hash=bundle.report.get("outputHash"),
        )
        db.add(version)
        db.flush()
        db.add_all(
            [
                AnalysisSection(
                    id=uuid.uuid4(),
                    analysis_version_id=version.id,
                    key=row["key"],
                    title=row["title"],
                    body=row["body"],
                    ordinal=index,
                    evidence_ids=list(row.get("evidenceIds") or []),
                )
                for index, row in enumerate(bundle.report.get("sections") or [])
            ]
        )
        db.add_all(
            [
                AnalysisEvidence(
                    id=uuid.uuid4(),
                    analysis_version_id=version.id,
                    evidence_id=row["id"],
                    kind=row["type"],
                    payload=row.get("value") or {},
                    source_ref=row.get("source"),
                    as_of=_parse_time(row.get("observedAt")),
                )
                for row in bundle.report.get("evidence") or []
            ]
        )
        ledger = UsageLedger(
            id=uuid.uuid4(),
            user_id=user_id,
            analysis_id=analysis.id,
            kind="consume",
            credits_delta=-cost,
            status="committed",
            idempotency_key=ledger_key,
            memo=f"Regenerated analysis {analysis.id} at {depth} depth",
        )
        db.add(ledger)
        db.flush()
        db.add(
            UsageReservation(
                id=uuid.uuid4(),
                user_id=user_id,
                idempotency_key=f"regen-reservation:{user_id}:{analysis_id}:{idempotency_key}",
                credits=cost,
                status="committed",
                expires_at=now + timedelta(minutes=30),
                committed_ledger_id=ledger.id,
                resolved_at=now,
            )
        )
        users.audit(
            db,
            user_id,
            "analysis.regenerated",
            "analysis",
            str(analysis.id),
            {"version": next_version, "timeframe": timeframe, "depth": depth, "credits": cost},
        )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            replay = db.scalar(
                select(UsageLedger).where(UsageLedger.idempotency_key == ledger_key)
            )
            if replay is None:
                raise
            return get_any(db, user_id, replay.analysis_id)

        return _load(db, analysis, version, idempotent_replay=False)
