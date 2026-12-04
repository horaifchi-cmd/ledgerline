"""Top up the demo account's credits for local testing.

    ENV_FILE=.env python -m app.tools.grant_demo_credits 60

Development only: it refuses unless APP_URL is a local address. It appends an
adjustment line to the ledger and never edits one. The extra credits count for
the current month, like the plan's own. Running it again the same day with the
same amount changes nothing.
"""

from __future__ import annotations

import sys
import uuid
from datetime import UTC, datetime

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..config import Settings, settings as default_settings
from ..models import UsageLedger
from .narrate_version import DEMO_USER_ID, Refused

MAX_CREDITS = 1000


def grant_demo_credits(
    db: Session, credits: int, *, settings: Settings = default_settings, user_id: uuid.UUID = DEMO_USER_ID
) -> bool:
    """Return True when a line was added, False when it already existed."""

    if not settings.is_local:
        raise Refused("demo credits can only be added where APP_URL is a local address")
    if not 0 < credits <= MAX_CREDITS:
        raise Refused(f"choose between 1 and {MAX_CREDITS} credits")
    today = datetime.now(UTC).date().isoformat()
    added = db.execute(
        insert(UsageLedger)
        .values(
            id=uuid.uuid4(),
            user_id=user_id,
            kind="adjustment",
            credits_delta=credits,
            status="committed",
            idempotency_key=f"demo-topup:{user_id}:{today}:{credits}",
            memo=f"Local demo top-up {today}",
        )
        .on_conflict_do_nothing(index_elements=[UsageLedger.idempotency_key])
        .returning(UsageLedger.id)
    ).first()
    db.commit()
    return added is not None


def main(argv: list[str] | None = None) -> int:
    from ..db import SessionLocal

    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1 or not args[0].isdigit():
        print("usage: python -m app.tools.grant_demo_credits <credits>", file=sys.stderr)
        return 2
    with SessionLocal() as db:
        try:
            added = grant_demo_credits(db, int(args[0]))
        except Refused as error:
            print(f"refused: {error}", file=sys.stderr)
            return 1
    print(f"added {args[0]} demo credits" if added else "already added today; nothing changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
