"""Move near-duplicate demo analyses to the trash.

    python -m app.tools.tidy_demo            # list what would move
    python -m app.tools.tidy_demo --apply    # move them (restorable in History)

For the demo account only. Reports with the same instrument, timeframe and depth
count as duplicates; the newest is kept, as is anything with notes. Nothing is
deleted and no credits change.
"""

from __future__ import annotations

import sys
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Analysis, AnalysisVersion, Note
from ..repositories import analyses as analysis_repo
from .narrate_version import DEMO_USER_ID


def duplicates(db: Session, user_id: uuid.UUID = DEMO_USER_ID) -> list[Analysis]:
    rows = db.scalars(
        select(Analysis)
        .where(Analysis.user_id == user_id, Analysis.deleted_at.is_(None))
        .order_by(Analysis.updated_at.desc(), Analysis.id)
    ).all()
    noted = set(
        db.scalars(
            select(AnalysisVersion.analysis_id).join(Note, Note.analysis_version_id == AnalysisVersion.id)
        ).all()
    )
    seen: set[tuple] = set()
    extra: list[Analysis] = []
    for row in rows:
        key = (row.instrument_id, row.timeframe, row.depth)
        if key in seen and row.id not in noted:
            extra.append(row)
        seen.add(key)
    return extra


def tidy(db: Session, *, apply: bool, user_id: uuid.UUID = DEMO_USER_ID) -> int:
    extra = duplicates(db, user_id)
    if apply:
        for row in extra:
            analysis_repo.soft_delete(db, user_id, row.id)
    return len(extra)


def main(argv: list[str] | None = None) -> int:
    from ..db import SessionLocal

    apply = "--apply" in (sys.argv[1:] if argv is None else argv)
    with SessionLocal() as db:
        count = tidy(db, apply=apply)
    print(f"{count} duplicate demo analyses {'moved to the trash' if apply else 'would move (run with --apply)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
