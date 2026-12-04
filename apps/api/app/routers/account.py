"""Identity, entitlements, profile, and usage. All reads are scoped to the session."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ..cache import TokenBucket
from ..config import settings
from ..db import get_db
from ..dependencies import CurrentAccount, current_account
from ..plans import plan_for
from ..repositories import analyses as analysis_repo
from ..repositories import deletion, users
from ..session import SESSION_COOKIE
from ..schemas import AccountDeletion, EntitlementsOut, MeResponse, ProfileOut, ProfilePatch, UsageOut
from ..timeframes import DEPTHS, TIMEFRAMES

router = APIRouter(tags=["account"])

# Profile writes are cheap but should not be scriptable at high rate.
profile_bucket = TokenBucket(capacity=20, refill_per_second=20 / 60)


def _me(account_id: CurrentAccount) -> MeResponse:
    account = account_id.account
    entitlement = account.entitlement
    features = entitlement.features or {}
    return MeResponse(
        user={
            "id": str(account.user_id),
            "email": account.email,
            "name": account.name,
            "provider": account.auth_provider,
        },
        entitlements=EntitlementsOut(
            plan=entitlement.plan,
            creditsPerPeriod=entitlement.credits_per_period,
            maxWatchlist=entitlement.max_watchlist,
            historyMonths=entitlement.history_months,
            timeframes=list(plan_for(entitlement.plan).timeframes),
            depths=list(plan_for(entitlement.plan).depths),
            historyDays=plan_for(entitlement.plan).history_days,
            copilotMessages=plan_for(entitlement.plan).copilot_messages,
            advancedDepth=bool(features.get("advancedDepth", False)),
            export=bool(features.get("export", False)),
        ),
        profile=ProfileOut.from_row(account.profile),
    )


@router.delete("/me")
def delete_me(
    body: AccountDeletion,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> JSONResponse:
    if account.account.auth_provider == "demo":
        raise HTTPException(status_code=403, detail={"code": "demo_account", "message": "The shared demo account can't be deleted."})
    if body.confirm.strip().lower() != account.account.email.lower():
        raise HTTPException(status_code=422, detail={"code": "confirmation_mismatch", "message": "Type your account email exactly to confirm."})
    deletion.delete_account(db, account.account.user_id)
    response = JSONResponse({"ok": True})
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="lax", secure=settings.app_url.startswith("https://"))
    return response


@router.get("/me", response_model=MeResponse)
def me(account: CurrentAccount = Depends(current_account)) -> MeResponse:
    return _me(account)


@router.get("/usage", response_model=UsageOut)
def usage(
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> UsageOut:
    summary = users.usage_summary(db, account.account)
    summary["copilotUsed"] = analysis_repo.copilot_used(db, account.account.user_id)
    summary["copilotLimit"] = plan_for(account.account.entitlement.plan).copilot_messages
    return UsageOut.model_validate(summary)


@router.get("/profile", response_model=ProfileOut)
def get_profile(account: CurrentAccount = Depends(current_account)) -> ProfileOut:
    return ProfileOut.from_row(account.account.profile)


@router.patch("/profile", response_model=ProfileOut)
def update_profile(
    patch: ProfilePatch,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> ProfileOut:
    allowed, retry_after = profile_bucket.consume(account.session.user_id)
    if not allowed:
        raise HTTPException(
            status_code=429,
            headers={"Retry-After": str(max(1, int(retry_after + 0.999)))},
            detail={"code": "rate_limited", "message": "Too many profile changes. Try again shortly."},
        )
    if not patch.model_fields_set and not patch.clearRiskPerTrade:
        raise HTTPException(
            status_code=422,
            detail={"code": "empty_patch", "message": "Send at least one field to change."},
        )
    profile = account.account.profile
    changed: dict[str, object] = {}
    if patch.timezone is not None:
        changed["timezone"] = (profile.timezone, patch.timezone)
        profile.timezone = patch.timezone
    if patch.defaultTimeframe is not None:
        changed["defaultTimeframe"] = (profile.default_timeframe, patch.defaultTimeframe)
        profile.default_timeframe = patch.defaultTimeframe
    if patch.defaultDepth is not None:
        if patch.defaultDepth == "advanced" and not account.account.entitlement.features.get("advancedDepth"):
            raise HTTPException(
                status_code=403,
                detail={"code": "not_entitled", "message": "Advanced depth is not included in your plan."},
            )
        changed["defaultDepth"] = (profile.default_depth, patch.defaultDepth)
        profile.default_depth = patch.defaultDepth
    if patch.riskPerTrade is not None:
        changed["riskPerTrade"] = (str(profile.risk_per_trade), patch.riskPerTrade)
        profile.risk_per_trade = patch.riskPerTrade
    if patch.clearRiskPerTrade:
        changed["riskPerTrade"] = (str(profile.risk_per_trade), None)
        profile.risk_per_trade = None
    if patch.maxPositionPct is not None:
        changed["maxPositionPct"] = (str(profile.max_position_pct), patch.maxPositionPct)
        profile.max_position_pct = patch.maxPositionPct

    users.audit(
        db,
        account.account.user_id,
        "profile.update",
        "profile",
        str(account.account.user_id),
        {"fields": sorted(changed)},
    )
    db.commit()
    db.refresh(profile)
    return ProfileOut.from_row(profile)
