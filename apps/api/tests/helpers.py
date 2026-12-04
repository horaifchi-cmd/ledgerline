"""Shared test helpers."""

from __future__ import annotations

import time
import uuid

from fastapi.testclient import TestClient

from app.session import SESSION_COOKIE, create_session_token


def signed_in(
    client: TestClient,
    user_id: uuid.UUID,
    email: str,
    plan: str = "pro",
    issued_at: int | None = None,
) -> TestClient:
    token = create_session_token(str(user_id), email, plan, issued_at=issued_at)
    client.cookies.set(SESSION_COOKIE, token)
    return client


def expired_at() -> int:
    return int(time.time()) - 8 * 24 * 3600
