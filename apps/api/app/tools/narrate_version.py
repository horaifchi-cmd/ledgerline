"""Add an AI note to an already stored demo version.

    ENV_FILE=.env python -m app.tools.narrate_version <version_id>

No new version, no credit charge. Restricted to the demo account's synthetic
reports, and a version that already has a note is left alone. The model call is
real: it is billed and counts against the monthly budget. A failed or rejected
note changes nothing in the stored version.
"""

from __future__ import annotations

import sys
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Analysis, AnalysisVersion
from ..narration import NarrationResult, generate_narrative
from ..narration.provider import NarrativeProvider
from ..repositories import users

DEMO_USER_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")


class Refused(Exception):
    pass


def narrate_version(
    db: Session,
    version_id: uuid.UUID,
    *,
    provider: NarrativeProvider | None = None,
    demo_user_id: uuid.UUID = DEMO_USER_ID,
) -> NarrationResult:
    # The row lock stops two operators paying for the same note.
    version = db.scalar(select(AnalysisVersion).where(AnalysisVersion.id == version_id).with_for_update())
    if version is None or not version.report:
        raise Refused("no stored report with that version id")
    analysis = db.get(Analysis, version.analysis_id)
    if analysis is None or analysis.user_id != demo_user_id:
        raise Refused("only the demo account's versions can be narrated this way")
    source = (version.report.get("facts") or {}).get("source")
    evidence = version.report.get("evidence") or []
    if source != "fixture-synthetic" or any(row.get("quality") == "reported" for row in evidence):
        raise Refused("only reports built entirely on synthetic demo data can be narrated this way")
    if (version.report.get("narrative") or {}).get("status") == "ok":
        raise Refused("this version already has an AI note; notes are generated once")

    result = generate_narrative(version.report, provider=provider)
    if result.status != "ok":
        db.rollback()
        return result
    version.report = {**version.report, "narrative": result.narrative}
    version.prompt_version = result.prompt_version
    version.model = result.model
    users.audit(db, demo_user_id, "analysis.version_narrated", "analysis_version", str(version.id), {})
    db.commit()
    return result


def main(argv: list[str] | None = None) -> int:
    from ..db import SessionLocal

    args = sys.argv[1:] if argv is None else argv
    try:
        version_id = uuid.UUID(args[0]) if len(args) == 1 else None
    except ValueError:
        version_id = None
    if version_id is None:
        print("usage: python -m app.tools.narrate_version <version_id>", file=sys.stderr)
        return 2
    with SessionLocal() as db:
        try:
            result = narrate_version(db, version_id)
        except Refused as error:
            print(f"refused: {error}", file=sys.stderr)
            return 1
    if result.status != "ok":
        reason = result.narrative["reason"]["code"]
        issues = sorted({issue["code"] for issue in result.narrative["validation"]["issues"]})
        print(f"no note stored: {reason} {issues}", file=sys.stderr)
        return 1
    print(f"note stored for version {version_id}; cost USD {result.narrative.get('costUsd') or 'unpriced'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
