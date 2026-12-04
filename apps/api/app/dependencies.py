"""Shared FastAPI dependencies."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from .db import get_db
from .repositories import users
from .session import SessionContext, require_session


@dataclass(frozen=True)
class CurrentAccount:
    session: SessionContext
    account: users.Account


def current_account(
    request: Request,
    db: Session = Depends(get_db),
    session: SessionContext = Depends(require_session),
) -> CurrentAccount:
    """Resolve the signed session to a live account row.

    A valid signature over an unknown or deleted user yields 401, never 500: the
    client cannot mint an account by signing its own cookie with the demo secret.
    """
    try:
        account = users.load_account(db, users.parse_user_id(session.user_id))
    except users.NotFound:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=401,
            detail={"code": "unauthorized", "message": "This session is no longer valid."},
        ) from None
    request.state.account = account
    return CurrentAccount(session=session, account=account)
