"""Analysis history, deterministic generation, and immutable report reads.

Generation is synchronous over frozen stored bars. The deterministic package
computes every number and its hashes before any narrative provider exists; no
model is called and no trade target is produced.
"""

from __future__ import annotations

import base64
from datetime import UTC, datetime
import json
from typing import Annotated, Any, Literal
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ledgerline_analytics import AnalysisError, Bar, analyze
from ledgerline_analytics.config import ENGINE_VERSION, METHOD_VERSION
from ledgerline_analytics.indicators import ema

from ..cache import TokenBucket
from ..copilot import answer_analysis_question
from ..db import get_db
from ..dependencies import CurrentAccount, current_account
from ..models import Analysis
from ..plans import plan_for
from ..narration import generate_narrative
from ..readers import plain, plain_values
from ..repositories import analyses as analysis_repo
from ..repositories import bars as bars_repo
from ..repositories import instruments as instrument_repo
from ..schemas import (
    AnalysisCompareEvidenceChangeOut,
    AnalysisCompareOut,
    AnalysisCompareSectionOut,
    AnalysisHistoryOut,
    AnalysisNoteCreate,
    AnalysisNoteListOut,
    AnalysisNoteOut,
    AnalysisPatch,
    AnalysisRegenerate,
    AnalysisVersionOut,
    AnalysisCreate,
    AnalysisDetailOut,
    AnalysisPreviewOut,
    AnalysisRowOut,
    AnalysisSectionOut,
    AnalysisEvidenceOut,
    CopilotAnswerOut,
    CopilotAsk,
)
from ..timeframes import DEPTH_COST, TIMEFRAMES

router = APIRouter(tags=["analyses"])

search_bucket = TokenBucket(capacity=60, refill_per_second=1)
analysis_bucket = TokenBucket(capacity=10, refill_per_second=10 / 60)
preview_bucket = TokenBucket(capacity=30, refill_per_second=30 / 60)
copilot_bucket = TokenBucket(capacity=60, refill_per_second=1)
context_bucket = TokenBucket(capacity=60, refill_per_second=1)

DISCLAIMER = (
    "Demo data, not live market data. This is a research report, not a recommendation, "
    "forecast, or order instruction."
)

def _history(user_id, limit: int) -> select:
    return (
        select(Analysis)
        .options(joinedload(Analysis.instrument))
        .where(Analysis.user_id == user_id)
        .order_by(Analysis.created_at.desc())
        .limit(limit)
    )

def _encode_cursor(analysis: Analysis) -> str:
    payload = json.dumps(
        {"updatedAt": analysis.updated_at.isoformat(), "id": str(analysis.id)},
        separators=(",", ":"),
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")

def _decode_cursor(cursor: str | None) -> tuple[datetime | None, uuid.UUID | None]:
    if not cursor:
        return None, None
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
        updated_at = datetime.fromisoformat(str(payload["updatedAt"]).replace("Z", "+00:00"))
        analysis_id = uuid.UUID(str(payload["id"]))
    except (ValueError, KeyError, TypeError):
        raise HTTPException(
            status_code=400,
            detail={"code": "cursor_invalid", "message": "The history cursor is malformed. Start from the first page."},
        ) from None
    if updated_at.tzinfo is None:
        updated_at = updated_at.replace(tzinfo=UTC)
    return updated_at, analysis_id

@router.get("/analyses", response_model=AnalysisHistoryOut)
def list_analyses(
    q: str = Query(default="", max_length=80),
    symbol: str | None = Query(default=None, max_length=16),
    timeframe: Literal["1D", "4H", "1H", "30m", "15m"] | None = None,
    depth: Literal["basic", "deep", "advanced"] | None = None,
    status: Literal["all", "queued", "running", "succeeded", "failed", "canceled"] | None = None,
    includeDeleted: bool = False,
    cursor: str | None = Query(default=None, max_length=512),
    limit: int = Query(default=25, ge=1, le=50),
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> AnalysisHistoryOut:
    query = " ".join(q.split())
    normalized_symbol = symbol.strip().upper() if symbol else None
    cursor_updated_at, cursor_id = _decode_cursor(cursor)
    rows, has_more, total = analysis_repo.history(
        db,
        account.account.user_id,
        query=query,
        symbol=normalized_symbol,
        timeframe=timeframe,
        depth=depth,
        status=None if status in (None, "all") else status,
        include_deleted=includeDeleted,
        cursor_updated_at=cursor_updated_at,
        cursor_id=cursor_id,
        limit=limit,
    )
    items = [
        AnalysisRowOut.from_row(analysis, latest_version=latest_version)
        for analysis, latest_version in rows
    ]
    next_cursor = _encode_cursor(rows[-1][0]) if has_more and rows else None
    return AnalysisHistoryOut(
        items=items,
        nextCursor=next_cursor,
        total=total,
        limit=limit,
        includeDeleted=includeDeleted,
    )

@router.post("/analyses", response_model=AnalysisDetailOut, status_code=201)
def create_analysis(
    body: AnalysisCreate,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> AnalysisDetailOut:
    _consume(analysis_bucket, account, "Too many analysis runs. Try again shortly.")
    key = (idempotency_key or "").strip()
    if not key:
        raise HTTPException(
            status_code=400,
            detail={"code": "idempotency_key_required", "message": "Send an Idempotency-Key header with the request."},
        )
    if len(key) > 200:
        raise HTTPException(
            status_code=400,
            detail={"code": "idempotency_key_invalid", "message": "Idempotency-Key must be 200 characters or fewer."},
        )

    with analysis_repo.generation_lock(account.account.user_id):
        return _create_locked(body, key, account, db)


def _create_locked(body: AnalysisCreate, key: str, account: CurrentAccount, db: Session) -> AnalysisDetailOut:
    replay = analysis_repo.by_idempotency(db, account.account.user_id, key)
    if replay is not None:
        return _detail(replay)

    timeframe = body.timeframe or account.account.profile.default_timeframe
    depth = body.depth or account.account.profile.default_depth
    instrument = instrument_repo.by_symbol(db, body.symbol)
    if instrument is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "instrument_not_found", "message": f"No supported instrument {body.symbol!r}."},
        )
    _authorize(account, timeframe, depth)
    cost = DEPTH_COST[depth]

    try:
        report = _run_engine(account, db, instrument.symbol, timeframe, depth)
    except bars_repo.BarSeriesError as error:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "bars_inconsistent",
                "message": "Stored bars mix providers or adjustment states. Nothing was estimated.",
            },
        ) from error
    except AnalysisError as error:
        raise HTTPException(
            status_code=422,
            detail={"code": error.code, "message": error.message, "details": error.details},
        ) from error

    if report.payload["status"] != "ok":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "insufficient_history",
                "message": "The stored series is shorter than the 260 closed bars required. Nothing was charged.",
                "available": _primary_count(account, db, instrument.id, timeframe),
                "required": 260,
            },
        )

    try:
        analysis_repo.require_credits(db, account.account.user_id, cost)
    except analysis_repo.InsufficientCredits as error:
        raise _insufficient_credits(error) from error
    narration = generate_narrative(report.payload)
    narrated_report = {**report.payload, "narrative": narration.narrative}
    data_as_of = datetime.fromisoformat(report.payload["dataAsOf"].replace("Z", "+00:00")).astimezone(UTC)
    bundle = analysis_repo.AnalysisBundle(
        input_hash=report.payload["inputHash"],
        fact_bundle={
            "symbol": instrument.symbol,
            "timeframe": timeframe,
            "depth": depth,
            "frames": report.payload.get("frames", {}),
            "regime": report.payload.get("regime"),
            "alignment": report.payload.get("alignment"),
        },
        report=narrated_report,
        engine_version=report.payload["engineVersion"],
        method_version=METHOD_VERSION,
        report_schema_version=report.payload["schemaVersion"],
        data_as_of=data_as_of,
        status="succeeded",
        prompt_version=narration.prompt_version,
        model=narration.model,
    )
    try:
        stored = analysis_repo.create(
            db,
            user_id=account.account.user_id,
            instrument=instrument,
            timeframe=timeframe,
            depth=depth,
            idempotency_key=key,
            cost=cost,
            bundle=bundle,
        )
    except analysis_repo.InsufficientCredits as error:
        raise _insufficient_credits(error) from error
    return _detail(stored)

@router.get("/analyses/{analysis_id}", response_model=AnalysisDetailOut)
def get_analysis(
    analysis_id: str,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> AnalysisDetailOut:
    try:
        import uuid

        parsed = uuid.UUID(analysis_id)
    except (ValueError, AttributeError):
        raise HTTPException(status_code=404, detail={"code": "analysis_not_found", "message": "No analysis with that id."}) from None
    stored = analysis_repo.get(db, account.account.user_id, parsed)
    if stored is None:
        raise HTTPException(status_code=404, detail={"code": "analysis_not_found", "message": "No analysis with that id."})
    return _detail(stored)

@router.post("/analyses/{analysis_id}/copilot", response_model=CopilotAnswerOut)
def ask_copilot(
    analysis_id: str,
    body: CopilotAsk,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> CopilotAnswerOut:
    _consume(copilot_bucket, account, "Too many copilot questions. Try again shortly.")
    try:
        parsed = uuid.UUID(analysis_id)
    except (ValueError, AttributeError):
        raise HTTPException(status_code=404, detail={"code": "analysis_not_found", "message": "No analysis with that id."}) from None
    stored = analysis_repo.get(db, account.account.user_id, parsed)
    if stored is None:
        raise HTTPException(status_code=404, detail={"code": "analysis_not_found", "message": "No analysis with that id."})
    report = stored.version.report or {}
    if not report.get("sections"):
        raise HTTPException(status_code=409, detail={"code": "report_unavailable", "message": "That report has no findings to answer from."})
    user_id = account.account.user_id
    plan = plan_for(account.account.entitlement.plan)
    # Count and record under the same lock, so parallel questions cannot slip past.
    with analysis_repo.generation_lock(user_id):
        if analysis_repo.copilot_used(db, user_id) >= plan.copilot_messages:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "copilot_limit",
                    "message": f"You've used all {plan.copilot_messages} questions this month on the {plan.name} plan.",
                },
            )
        try:
            answer = answer_analysis_question(report, body.question)
        except ValueError:
            raise HTTPException(status_code=422, detail={"code": "question_invalid", "message": "Ask a plain-text question about this stored analysis."}) from None
        # A refusal or an error costs nothing.
        if answer["intent"] != "out_of_scope":
            analysis_repo.record_copilot_question(db, user_id, stored.analysis.id)
    return CopilotAnswerOut(analysisId=str(stored.analysis.id), **answer)


def _analysis_uuid(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except (ValueError, AttributeError):
        raise HTTPException(
            status_code=404,
            detail={"code": "analysis_not_found", "message": "No analysis with that id."},
        ) from None

def _insufficient_credits(error: analysis_repo.InsufficientCredits) -> HTTPException:
    return HTTPException(
        status_code=402,
        detail={
            "code": "insufficient_credits",
            "message": f"This run needs {error.required} credits; {error.remaining} remain.",
            "creditsRequired": error.required,
            "creditsRemaining": error.remaining,
        },
    )


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=404,
        detail={"code": "analysis_not_found", "message": "No analysis with that id."},
    )

@router.patch("/analyses/{analysis_id}", response_model=AnalysisDetailOut)
def update_analysis(
    analysis_id: str,
    body: AnalysisPatch,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> AnalysisDetailOut:
    parsed = _analysis_uuid(analysis_id)
    stored = analysis_repo.rename(db, account.account.user_id, parsed, body.title)
    if stored is None:
        raise _not_found()
    return _detail(stored)

@router.delete("/analyses/{analysis_id}", response_model=AnalysisDetailOut)
def delete_analysis(
    analysis_id: str,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> AnalysisDetailOut:
    parsed = _analysis_uuid(analysis_id)
    if analysis_repo.get_any(db, account.account.user_id, parsed) is None:
        raise _not_found()
    stored = analysis_repo.soft_delete(db, account.account.user_id, parsed)
    if stored is None:
        raise _not_found()
    return _detail(stored)

@router.post("/analyses/{analysis_id}/restore", response_model=AnalysisDetailOut)
def restore_analysis(
    analysis_id: str,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> AnalysisDetailOut:
    parsed = _analysis_uuid(analysis_id)
    if analysis_repo.get_any(db, account.account.user_id, parsed) is None:
        raise _not_found()
    stored = analysis_repo.restore(db, account.account.user_id, parsed)
    if stored is None:
        raise _not_found()
    return _detail(stored)

@router.get("/analyses/{analysis_id}/notes", response_model=AnalysisNoteListOut)
def list_notes(
    analysis_id: str,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> AnalysisNoteListOut:
    parsed = _analysis_uuid(analysis_id)
    stored = analysis_repo.get(db, account.account.user_id, parsed)
    if stored is None:
        raise _not_found()
    version_numbers = {row.id: row.version for row in stored.versions}
    return AnalysisNoteListOut(items=[_note_out(row, version_numbers) for row in stored.notes])

@router.post("/analyses/{analysis_id}/notes", response_model=AnalysisNoteOut, status_code=201)
def create_note(
    analysis_id: str,
    body: AnalysisNoteCreate,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> AnalysisNoteOut:
    parsed = _analysis_uuid(analysis_id)
    stored = analysis_repo.get(db, account.account.user_id, parsed)
    if stored is None:
        raise _not_found()
    note = analysis_repo.add_note(db, account.account.user_id, parsed, body.body)
    if note is None:
        raise _not_found()
    return _note_out(note, {stored.version.id: stored.version.version})

@router.post("/analyses/{analysis_id}/regenerate", response_model=AnalysisDetailOut)
def regenerate_analysis(
    analysis_id: str,
    body: AnalysisRegenerate,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> AnalysisDetailOut:
    _consume(analysis_bucket, account, "Too many analysis runs. Try again shortly.")
    key = (idempotency_key or body.idempotencyKey or "").strip()
    if not key:
        raise HTTPException(
            status_code=400,
            detail={"code": "idempotency_key_required", "message": "Send an Idempotency-Key header with the request."},
        )
    if len(key) > 200:
        raise HTTPException(
            status_code=400,
            detail={"code": "idempotency_key_invalid", "message": "Idempotency-Key must be 200 characters or fewer."},
        )
    parsed = _analysis_uuid(analysis_id)
    with analysis_repo.generation_lock(account.account.user_id):
        return _regenerate_locked(parsed, body, key, account, db)


def _regenerate_locked(
    parsed: uuid.UUID, body: AnalysisRegenerate, key: str, account: CurrentAccount, db: Session
) -> AnalysisDetailOut:
    replay = analysis_repo.regeneration_replay(db, account.account.user_id, parsed, key)
    if replay is not None:
        return _detail(replay)
    stored = analysis_repo.get(db, account.account.user_id, parsed)
    if stored is None:
        raise _not_found()
    timeframe = body.timeframe or stored.analysis.timeframe
    depth = body.depth or stored.analysis.depth
    _authorize(account, timeframe, depth)
    cost = DEPTH_COST[depth]
    try:
        report = _run_engine(account, db, stored.analysis.instrument.symbol, timeframe, depth)
    except bars_repo.BarSeriesError as error:
        raise HTTPException(
            status_code=503,
            detail={"code": "bars_inconsistent", "message": "Stored bars mix providers or adjustment states. Nothing was estimated."},
        ) from error
    except AnalysisError as error:
        raise HTTPException(
            status_code=422,
            detail={"code": error.code, "message": error.message, "details": error.details},
        ) from error
    if report.payload["status"] != "ok":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "insufficient_history",
                "message": "The stored series is shorter than the 260 closed bars required. Nothing was charged.",
                "available": _primary_count(account, db, stored.analysis.instrument_id, timeframe),
                "required": 260,
            },
        )
    try:
        analysis_repo.require_credits(db, account.account.user_id, cost)
    except analysis_repo.InsufficientCredits as error:
        raise _insufficient_credits(error) from error
    narration = generate_narrative(report.payload)
    narrated_report = {**report.payload, "narrative": narration.narrative}
    data_as_of = datetime.fromisoformat(report.payload["dataAsOf"].replace("Z", "+00:00")).astimezone(UTC)
    bundle = analysis_repo.AnalysisBundle(
        input_hash=report.payload["inputHash"],
        fact_bundle={
            "symbol": stored.analysis.instrument.symbol,
            "timeframe": timeframe,
            "depth": depth,
            "frames": report.payload.get("frames", {}),
            "regime": report.payload.get("regime"),
            "alignment": report.payload.get("alignment"),
        },
        report=narrated_report,
        engine_version=report.payload["engineVersion"],
        method_version=METHOD_VERSION,
        report_schema_version=report.payload["schemaVersion"],
        data_as_of=data_as_of,
        status="succeeded",
        prompt_version=narration.prompt_version,
        model=narration.model,
    )
    try:
        regenerated = analysis_repo.regenerate(
            db,
            user_id=account.account.user_id,
            analysis_id=parsed,
            timeframe=timeframe,
            depth=depth,
            idempotency_key=key,
            cost=cost,
            bundle=bundle,
        )
    except analysis_repo.InsufficientCredits as error:
        raise _insufficient_credits(error) from error
    if regenerated is None:
        raise _not_found()
    return _detail(regenerated)

@router.get("/analyses/{analysis_id}/compare", response_model=AnalysisCompareOut)
def compare_versions(
    analysis_id: str,
    from_version: int = Query(alias="from", ge=1),
    to_version: int = Query(alias="to", ge=1),
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> AnalysisCompareOut:
    parsed = _analysis_uuid(analysis_id)
    stored = analysis_repo.get(db, account.account.user_id, parsed)
    if stored is None:
        raise _not_found()
    versions = {row.version: row for row in stored.versions}
    before = versions.get(from_version)
    after = versions.get(to_version)
    if before is None or after is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "version_not_found", "message": "One of those versions is not stored for this analysis."},
        )
    before_report = before.report or {}
    after_report = after.report or {}
    before_sections = {row.get("key"): row for row in before_report.get("sections") or []}
    after_sections = {row.get("key"): row for row in after_report.get("sections") or []}
    section_keys: list[str] = []
    for source in (after_sections, before_sections):
        for key in source:
            if key not in section_keys:
                section_keys.append(key)
    sections = [
        AnalysisCompareSectionOut(
            key=key,
            title=str((after_sections.get(key) or before_sections.get(key) or {}).get("title") or key),
            before=(before_sections.get(key) or {}).get("body"),
            after=(after_sections.get(key) or {}).get("body"),
        )
        for key in section_keys
    ]
    before_evidence = {row.get("id"): row for row in before_report.get("evidence") or []}
    after_evidence = {row.get("id"): row for row in after_report.get("evidence") or []}
    added = [after_evidence[key] for key in after_evidence if key not in before_evidence]
    removed = [before_evidence[key] for key in before_evidence if key not in after_evidence]
    changed_evidence = []
    for key in before_evidence:
        if key in after_evidence and before_evidence[key] != after_evidence[key]:
            changed_evidence.append(
                AnalysisCompareEvidenceChangeOut(
                    evidenceId=str(key),
                    before=before_evidence[key],
                    after=after_evidence[key],
                )
            )
    changed = bool(added or removed or changed_evidence or any(row.before != row.after for row in sections))
    return AnalysisCompareOut(
        analysisId=str(stored.analysis.id),
        title=stored.analysis.title or f"{stored.analysis.instrument.symbol} {stored.analysis.timeframe} {stored.analysis.depth}",
        fromVersion=from_version,
        toVersion=to_version,
        fromCreatedAt=before.created_at,
        toCreatedAt=after.created_at,
        changed=changed,
        sections=sections,
        evidenceAdded=added,
        evidenceRemoved=removed,
        evidenceChanged=changed_evidence,
    )

@router.get("/analyses/{analysis_id}/export.md")
def export_analysis(
    analysis_id: str,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> Response:
    entitlements = account.account.entitlement
    if not bool(entitlements.features.get("export")):
        raise HTTPException(
            status_code=403,
            detail={"code": "export_not_entitled", "message": "Markdown export requires an Elite entitlement."},
        )
    parsed = _analysis_uuid(analysis_id)
    stored = analysis_repo.get(db, account.account.user_id, parsed)
    if stored is None:
        raise _not_found()
    body = _markdown(stored)
    return Response(
        content=body,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="analysis-{analysis_id}.md"'},
    )

@router.get("/analysis/{symbol}", response_model=AnalysisPreviewOut)
def preview_analysis(
    symbol: str,
    timeframe: Literal["1D", "4H", "1H", "30m", "15m"] | None = None,
    depth: Literal["basic", "deep", "advanced"] | None = None,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> AnalysisPreviewOut:
    _consume(preview_bucket, account, "Too many preview requests. Try again shortly.")
    instrument = instrument_repo.by_symbol(db, symbol)
    if instrument is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "instrument_not_found", "message": f"No supported instrument {symbol.upper()!r}."},
        )
    chosen_tf = timeframe or account.account.profile.default_timeframe
    chosen_depth = depth or account.account.profile.default_depth
    _authorize(account, chosen_tf, chosen_depth)
    try:
        report = _run_engine(account, db, instrument.symbol, chosen_tf, chosen_depth)
    except bars_repo.BarSeriesError as error:
        raise HTTPException(status_code=503, detail={"code": "bars_inconsistent", "message": "Stored bars are not a single adjusted series."}) from error
    except AnalysisError as error:
        raise HTTPException(status_code=422, detail={"code": error.code, "message": error.message}) from error

    return AnalysisPreviewOut(
        symbol=instrument.symbol,
        name=instrument.name,
        exchange=instrument.exchange,
        timeframe=chosen_tf,
        timeframeLabel=report.payload["timeframeLabel"],
        depth=chosen_depth,
        status=report.payload["status"],
        dataAsOf=report.payload.get("dataAsOf"),
        engineVersion=report.payload["engineVersion"],
        methodVersion=METHOD_VERSION,
        reportSchemaVersion=report.payload["schemaVersion"],
        inputHash=report.payload["inputHash"],
        outputHash=report.payload["outputHash"],
        report=plain_values(report.payload),
        sections=_sections(plain_values(report.payload)),
        evidence=plain_values(report.payload.get("evidence") or []),
        creditsRequired=DEPTH_COST[chosen_depth],
        disclaimer=DISCLAIMER,
    )

@router.get("/instruments/{symbol}/context")
def chart_context(
    symbol: str,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """What the chart page shows, taken from the same engine run a report stores.

    Every timeframe is computed with all windows loaded, so its structure, levels,
    trend, regime and scenarios match a saved Deep report on the same bars. Nothing
    is saved or charged, and no model is called.
    """

    _consume(context_bucket, account, "Too many chart requests. Try again shortly.")
    frames: dict[str, Any] = {}
    for timeframe in TIMEFRAMES:
        try:
            payload = _run_engine(account, db, symbol.strip().upper(), timeframe, "advanced").payload
        except (AnalysisError, bars_repo.BarSeriesError) as error:
            if getattr(error, "code", "") == "instrument_not_found":
                raise HTTPException(status_code=404, detail={"code": "instrument_not_found", "message": "No supported instrument."}) from None
            frames[timeframe] = {"status": "unavailable"}
            continue
        if payload["status"] != "ok":
            frames[timeframe] = {"status": "insufficient_history"}
            continue
        facts = payload["facts"]
        closes = [float(bar.c) for bar in _closes(db, symbol, timeframe)]
        frames[timeframe] = {
            "status": "ok",
            **plain_values(
                {
                    "facts": facts,
                    "regime": payload["regime"],
                    "scenarios": payload["scenarios"],
                    "evidenceIds": [row["id"] for row in payload["evidence"]],
                }
            ),
            # Aligned with the bars, so the chart draws the averages the text cites.
            "ema20": [None if value is None else round(value, 4) for value in ema(closes, 20)],
            "ema50": [None if value is None else round(value, 4) for value in ema(closes, 50)],
        }
    return {"symbol": symbol.strip().upper(), "engineVersion": ENGINE_VERSION, "methodVersion": METHOD_VERSION, "frames": frames}


def _closes(db: Session, symbol: str, timeframe: str):
    instrument = instrument_repo.by_symbol(db, symbol)
    return bars_repo.load(db, instrument.id, timeframe, 300).bars if instrument else ()


def _authorize(account: CurrentAccount, timeframe: str, depth: str) -> None:
    if timeframe not in TIMEFRAMES:
        raise HTTPException(status_code=422, detail={"code": "unsupported_timeframe", "message": "Choose a supported timeframe."})
    if depth not in DEPTH_COST:
        raise HTTPException(status_code=422, detail={"code": "unsupported_depth", "message": "Choose a supported depth."})
    entitlements = account.account.entitlement
    plan = plan_for(entitlements.plan)
    if timeframe not in plan.timeframes:
        raise HTTPException(
            status_code=403,
            detail={"code": "timeframe_not_entitled", "message": f"The {plan.name} plan covers {', '.join(plan.timeframes)} reports."},
        )
    if depth == "advanced" and not bool(entitlements.features.get("advancedDepth")):
        raise HTTPException(status_code=403, detail={"code": "depth_not_entitled", "message": "Advanced depth requires an Elite plan."})
    if depth not in plan.depths:
        raise HTTPException(
            status_code=403,
            detail={"code": "depth_not_entitled", "message": f"That depth isn't part of the {plan.name} plan."},
        )

def _run_engine(account: CurrentAccount, db: Session, symbol: str, timeframe: str, depth: str):
    if depth == "basic":
        needed = [timeframe]
    elif depth == "deep":
        needed = sorted({timeframe, "1D", "4H", "1H"})
    else:
        needed = list(TIMEFRAMES)
    instrument = instrument_repo.by_symbol(db, symbol)
    if instrument is None:
        raise AnalysisError("instrument_not_found", f"No supported instrument {symbol!r}.")
    frames: dict[str, list[Bar]] = {}
    for tf in needed:
        series = bars_repo.load(db, instrument.id, tf, 300)
        if series.bars:
            frames[tf] = [
                Bar(t=point.t, o=point.o, h=point.h, l=point.l, c=point.c, v=point.v, source=series.source, adjusted=series.adjusted)
                for point in series.bars
            ]
    if timeframe not in frames:
        raise AnalysisError("bars_unavailable", f"No {timeframe} bars are stored for this symbol.")
    return analyze(instrument.symbol, timeframe, depth, frames)

def _primary_count(account: CurrentAccount, db: Session, instrument_id: int, timeframe: str) -> int:
    series = bars_repo.load(db, instrument_id, timeframe, 300)
    return series.count

def _consume(bucket: TokenBucket, account: CurrentAccount, message: str) -> None:
    allowed, retry_after = bucket.consume(account.session.user_id)
    if not allowed:
        raise HTTPException(
            status_code=429,
            headers={"Retry-After": str(max(1, int(retry_after + 0.999)))},
            detail={"code": "rate_limited", "message": message},
        )

def _sections(report: dict[str, Any]) -> list[AnalysisSectionOut]:
    return [
        AnalysisSectionOut(
            key=row["key"],
            title=row["title"],
            body=row["body"],
            status=row["status"],
            evidenceIds=list(row.get("evidenceIds") or []),
            ordinal=index,
        )
        for index, row in enumerate(report.get("sections") or [])
    ]

def _version_out(
    analysis: Analysis,
    version: analysis_repo.AnalysisVersion,
    counts: tuple[int, int] | None = None,
    ) -> AnalysisVersionOut:
    facts = version.fact_bundle or {}
    report = version.report or {}
    data_as_of = None
    if report.get("dataAsOf"):
        data_as_of = analysis_repo._parse_time(report.get("dataAsOf"))
    return AnalysisVersionOut(
        version=version.version,
        status=analysis.status,
        depth=str(facts.get("depth") or analysis.depth),
        timeframe=str(facts.get("timeframe") or analysis.timeframe),
        dataAsOf=data_as_of,
        createdAt=version.created_at,
        engineVersion=version.engine_version,
        methodVersion=report.get("methodVersion"),
        reportSchemaVersion=version.report_schema_version,
        promptVersion=version.prompt_version,
        model=version.model,
        narrativeStatus=(report.get("narrative") or {}).get("status") if isinstance(report, dict) else None,
        inputHash=version.input_hash,
        outputHash=version.output_hash,
        sectionCount=counts[0] if counts else 0,
        evidenceCount=counts[1] if counts else 0,
    )

def _note_out(note: analysis_repo.Note, versions: dict[uuid.UUID, int]) -> AnalysisNoteOut:
    return AnalysisNoteOut(
        id=str(note.id),
        body=note.body,
        version=versions.get(note.analysis_version_id, 0),
        createdAt=note.created_at,
    )

def _markdown(stored: analysis_repo.StoredAnalysis) -> str:
    analysis = stored.analysis
    version = stored.version
    report = version.report or {}
    facts = report.get("facts") or {}
    title = (analysis.title or f"{analysis.instrument.symbol} {analysis.timeframe} {analysis.depth}").replace("\n", " ").strip()
    lines = [
        f"# {title}",
        "",
        f"- Symbol: {analysis.instrument.symbol} ({analysis.instrument.name}, {analysis.instrument.exchange})",
        f"- Timeframe: {analysis.timeframe}",
        f"- Depth: {analysis.depth}",
        f"- Status: {analysis.status}",
        f"- Data as of: {analysis.data_as_of.isoformat() if analysis.data_as_of else 'unavailable'}",
        f"- Generated: {analysis.created_at.isoformat()}",
        f"- Version: {version.version} · engine {version.engine_version} · report schema {version.report_schema_version or 'unknown'}",
        f"- Input hash: {version.input_hash}",
        f"- Output hash: {version.output_hash or 'unavailable'}",
        "",
        "## Summary of findings",
        "",
        f"Regime: {((report.get('regime') or {}).get('label')) or 'unavailable'}",
        f"Alignment: {((report.get('alignment') or {}).get('summary')) or 'unavailable'}",
        f"Evidence strength: {((report.get('evidenceStrength') or {}).get('label')) or 'unavailable'}",
        "",
        "## Sections",
        "",
    ]
    for row in stored.sections:
        lines.extend([f"### {row.title}", "", plain(row.body), "", f"Evidence: {', '.join(row.evidence_ids) or 'none'}", ""])
    narrative = report.get("narrative") or {}
    if narrative.get("status") == "ok" and (narrative.get("validation") or {}).get("status") == "passed":
        lines.extend(["## AI research note", "", narrative.get("headline", {}).get("text", ""), ""])
        for paragraph in narrative.get("paragraphs") or []:
            lines.extend([f"**{paragraph.get('kind', '').replace('_', ' ')}**", "", paragraph.get("text", ""), ""])
    if stored.notes:
        lines.extend(["## Research notes", ""])
        for note in stored.notes:
            lines.extend([f"- {note.created_at.isoformat()}: {note.body}", ""])
    lines.extend(["## Evidence", ""])
    for row in stored.evidence:
        lines.append(f"- {row.evidence_id} ({row.kind}): {json.dumps(plain_values(row.payload), sort_keys=True, separators=(',', ':'))}")
    lines.extend(
        [
            "",
            "---",
            "",
            DISCLAIMER,
            "",
            "Research only. No target, probability, order, or execution path is produced by this report.",
            "",
        ]
    )
    return "\n".join(lines)

def _detail(stored: analysis_repo.StoredAnalysis) -> AnalysisDetailOut:
    analysis = stored.analysis
    version = stored.version
    report = version.report or {}
    sections = [
        AnalysisSectionOut(
            key=row.key,
            title=row.title,
            body=plain(row.body),
            status=report.get("sections", [{}])[row.ordinal].get("status", "ok") if row.ordinal < len(report.get("sections", [])) else "ok",
            evidenceIds=list(row.evidence_ids or []),
            ordinal=row.ordinal,
        )
        for row in stored.sections
    ]
    evidence = [
        AnalysisEvidenceOut(
            id=row.evidence_id,
            type=row.kind,
            value=plain_values(row.payload),
            source=plain(row.source_ref or "bars"),
            observedAt=row.as_of or analysis.data_as_of or analysis.created_at,
            quality="demo",
        )
        for row in stored.evidence
    ]
    version_numbers = {row.id: row.version for row in stored.versions}
    versions = [
        _version_out(analysis, row, stored.version_counts.get(row.id)) for row in stored.versions
    ]
    notes = [_note_out(row, version_numbers) for row in stored.notes]
    return AnalysisDetailOut(
        title=analysis.title or f"{analysis.instrument.symbol} · {analysis.timeframe} · {analysis.depth}",
 id=str(analysis.id),
        symbol=analysis.instrument.symbol,
        name=analysis.instrument.name,
        exchange=analysis.instrument.exchange,
        timeframe=analysis.timeframe,
        timeframeLabel=report.get("timeframeLabel", analysis.timeframe),
        depth=analysis.depth,
        status=analysis.status,
        dataAsOf=analysis.data_as_of,
        createdAt=analysis.created_at,
        updatedAt=analysis.updated_at,
        deletedAt=analysis.deleted_at,
        completedAt=analysis.finished_at,
        engineVersion=version.engine_version,
        methodVersion=version.report.get("methodVersion", METHOD_VERSION) if version.report else METHOD_VERSION,
        reportSchemaVersion=version.report_schema_version,
        inputHash=version.input_hash,
        outputHash=version.output_hash,
        promptVersion=version.prompt_version,
        model=version.model,
        narrativeStatus=(report.get("narrative") or {}).get("status") if isinstance(report, dict) else None,
        report=plain_values(report),
        sections=sections,
        evidence=evidence,
        creditsCharged=stored.credits_charged,
        idempotentReplay=stored.idempotent_replay,
        versions=versions,
        notes=notes,
    )
