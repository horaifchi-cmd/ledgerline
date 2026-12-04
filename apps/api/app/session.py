"""Signed demo sessions shared with the Next.js web app.

The web layer issues the HMAC-SHA256 token; the API verifies it independently.
A user id, plan, or entitlement sent in a request body is never trusted.
Token format: base64url(payload) + "." + base64url(hmac).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

from fastapi import HTTPException, Request

from .config import settings

SESSION_COOKIE = "mi_session"
SESSION_MAX_AGE_SECONDS = 60 * 60 * 24 * 7
PLANS = frozenset({"free", "pro", "elite"})


class SessionConfigurationError(RuntimeError):
    pass


@dataclass(frozen=True)
class SessionContext:
    user_id: str
    email: str
    plan: str
    issued_at: int


def _secret() -> bytes:
    if len(settings.session_secret) < 32:
        raise SessionConfigurationError(
            "SESSION_SECRET must be at least 32 characters on the API process"
        )
    return settings.session_secret.encode()


def _sign(payload: str) -> str:
    digest = hmac.new(_secret(), payload.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def _encode(payload: dict) -> str:
    return base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":")).encode()
    ).rstrip(b"=").decode()


def create_session_token(
    user_id: str, email: str, plan: str, issued_at: int | None = None
) -> str:
    if plan not in PLANS:
        raise ValueError("invalid plan")
    payload = _encode(
        {
            "userId": user_id,
            "email": email,
            "plan": plan,
            "issuedAt": int(issued_at if issued_at is not None else time.time()),
        }
    )
    return payload + "." + _sign(payload)


def read_session_token(token: str | None, now: float | None = None) -> SessionContext | None:
    if not token:
        return None
    parts = token.split(".")
    if len(parts) != 2:
        return None
    payload, signature = parts
    if not hmac.compare_digest(signature, _sign(payload)):
        return None
    try:
        raw = json.loads(
            base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)).decode()
        )
        user_id = raw.get("userId")
        email = raw.get("email")
        plan = raw.get("plan")
        issued_at = raw.get("issuedAt")
        if (
            not isinstance(user_id, str)
            or not isinstance(email, str)
            or plan not in PLANS
            or not isinstance(issued_at, int)
            or isinstance(issued_at, bool)
        ):
            return None
        age = int(now if now is not None else time.time()) - issued_at
        if age < 0 or age > SESSION_MAX_AGE_SECONDS:
            return None
    except (ValueError, TypeError, json.JSONDecodeError):
        return None
    return SessionContext(user_id=user_id, email=email, plan=plan, issued_at=issued_at)


def session_from_request(request: Request) -> SessionContext | None:
    return read_session_token(request.cookies.get(SESSION_COOKIE))


def require_session(request: Request) -> SessionContext:
    try:
        session = session_from_request(request)
    except SessionConfigurationError as exc:
        raise HTTPException(
            status_code=500,
            detail={"code": "session_not_configured", "message": str(exc)},
        ) from exc
    if session is None:
        raise HTTPException(
            status_code=401,
            detail={"code": "unauthorized", "message": "Sign in to continue."},
        )
    return session
