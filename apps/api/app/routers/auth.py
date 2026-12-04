"""Sign-in routes. Browsers reach them through the web app's own origin, so the
session cookie set here belongs to the site the reader is on."""

from __future__ import annotations

import logging
import re
from urllib.parse import urlencode, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth import google
from ..auth.email import EmailError, delivery, sender_from_settings
from ..auth.safety import client_ip, safe_next
from ..config import settings
from ..db import get_db
from ..repositories import auth as auth_repo
from ..session import SESSION_COOKIE, SESSION_MAX_AGE_SECONDS, create_session_token

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger("ledgerline.auth")

EMAIL = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$")
SENT_MESSAGE = "Check your inbox. The code expires in {minutes} minutes."


class CodeRequest(BaseModel):
    email: str = Field(max_length=254)
    code: str = Field(max_length=20)
    next: str | None = Field(default=None, max_length=512)


class EmailRequest(BaseModel):
    email: str = Field(max_length=254)


def _secure() -> bool:
    return settings.app_url.startswith("https://")


def _app(path: str) -> RedirectResponse:
    response = RedirectResponse(f"{settings.app_url}{path}", status_code=303)
    response.headers["referrer-policy"] = "no-referrer"
    return response


def _failed(code: str, next_path: str = "/") -> RedirectResponse:
    query = {"error": code}
    if next_path != "/":
        query["next"] = next_path
    return _app(f"/sign-in?{urlencode(query)}")


def _signed_in(db: Session, next_path: str, failure: str, **identity) -> RedirectResponse:
    try:
        user, plan = auth_repo.sign_in(db, **identity)
    except auth_repo.AccountUnavailable:
        db.rollback()
        return _failed(failure, next_path)
    response = _app(next_path)
    _set_session(response, user, plan)
    return response


def _set_session(response, user, plan: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(str(user.id), user.email, plan),
        max_age=SESSION_MAX_AGE_SECONDS,
        path="/",
        httponly=True,
        samesite="lax",
        secure=_secure(),
    )


@router.post("/code")
def verify_code(body: CodeRequest, db: Session = Depends(get_db)) -> JSONResponse:
    email = body.email.strip().lower()
    code = "".join(body.code.split())
    invalid = HTTPException(
        status_code=400,
        detail={"code": "code_invalid", "message": "That code isn't right or has expired."},
    )
    if not EMAIL.fullmatch(email) or not re.fullmatch(r"[0-9]{6}", code):
        raise invalid
    if not auth_repo.consume_code(db, email, code):
        raise invalid
    try:
        user, plan = auth_repo.sign_in(db, email=email, provider="email")
    except auth_repo.AccountUnavailable:
        db.rollback()
        raise invalid from None
    response = JSONResponse({"ok": True, "next": safe_next(body.next)})
    _set_session(response, user, plan)
    return response


@router.get("/config")
def auth_config() -> dict:
    """What the sign-in page may offer. No secrets."""

    return {"google": settings.google_configured, "demo": settings.demo_enabled, "emailDelivery": delivery(settings)}


@router.post("/code/request")
def request_code(body: EmailRequest, request: Request, db: Session = Depends(get_db)) -> dict:
    email = body.email.strip().lower()
    if not EMAIL.fullmatch(email):
        raise HTTPException(status_code=422, detail={"code": "invalid_email", "message": "Enter a valid email address."})
    try:
        sender = sender_from_settings(settings)
        code = auth_repo.issue_code(db, email, client_ip(request), settings.code_ttl_minutes)
        sender.send_sign_in_code(to=email, code=code, minutes=settings.code_ttl_minutes)
    except auth_repo.RateLimited:
        raise HTTPException(
            status_code=429,
            headers={"Retry-After": "3600"},
            detail={"code": "rate_limited", "message": "That's a few codes already. Please try again in an hour."},
        ) from None
    except EmailError as error:
        logger.error("sign-in email not sent: %s", error)
        raise HTTPException(
            status_code=503,
            detail={"code": "email_failed", "message": "We couldn't send the email just now. Please try again."},
        ) from None
    # Identical for known and unknown addresses: nothing here reveals accounts.
    minutes = settings.code_ttl_minutes
    return {"ok": True, "expiresInMinutes": minutes, "message": SENT_MESSAGE.format(minutes=minutes)}


@router.get("/google/start")
def google_start(next: str | None = None) -> RedirectResponse:
    if not settings.google_configured:
        return _failed("google_unavailable", safe_next(next))
    url, cookie = google.begin(settings, safe_next(next))
    response = RedirectResponse(url, status_code=303)
    response.set_cookie(
        google.FLOW_COOKIE,
        cookie,
        max_age=google.FLOW_MAX_AGE_SECONDS,
        path="/v1/auth/google",
        httponly=True,
        samesite="lax",
        secure=_secure(),
    )
    return response


@router.get("/google/callback")
def google_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    response = _google_result(request, code, state, error, db)
    response.delete_cookie(google.FLOW_COOKIE, path="/v1/auth/google")
    return response


def _google_result(request: Request, code: str | None, state: str | None, error: str | None, db: Session) -> RedirectResponse:
    if not settings.google_configured:
        return _failed("google_unavailable")
    try:
        flow = google.read_flow(settings, request.cookies.get(google.FLOW_COOKIE), state)
        next_path = safe_next(flow.get("next"))
        if error:
            return _failed("google_cancelled" if error == "access_denied" else "google_failed", next_path)
        if not code:
            raise google.GoogleError("missing code")
        token = google.exchange_code(settings, code, flow["verifier"])
        identity = google.verify_id_token(settings, token, flow["nonce"])
    except (google.GoogleError, KeyError, ValueError) as failure:
        logger.warning("Google sign-in rejected: %s", failure)
        return _failed("google_cancelled" if error == "access_denied" else "google_failed")
    return _signed_in(
        db, next_path, "google_failed",
        email=identity.email, provider="google", google_sub=identity.sub, name=identity.name,
    )


@router.post("/sign-out")
def sign_out(request: Request) -> JSONResponse:
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc != urlsplit(settings.app_url).netloc:
        raise HTTPException(status_code=403, detail={"code": "origin_mismatch", "message": "That request was refused."})
    response = JSONResponse({"ok": True})
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="lax", secure=_secure())
    return response
