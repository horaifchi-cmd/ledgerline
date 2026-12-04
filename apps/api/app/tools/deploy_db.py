"""Prepare a deployed database. Safe to run on every deploy.

    python -m app.tools.deploy_db

Applies each migration once, in order, and records it, so a migration file is
never edited after release: add a new one. Loads the instrument universe and,
while no licensed feed exists, demo price bars. It never creates the demo
account or any other user.
"""

from __future__ import annotations

from pathlib import Path

import psycopg
from sqlalchemy import func, select

from ..config import settings
from ..db import SessionLocal
from ..models import MarketBar
from ..seed_bars import seed as seed_bars
from ..seed_universe import seed as seed_universe

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


def _dsn() -> str:
    return settings.database_url.replace("postgresql+psycopg://", "postgresql://", 1)


def apply_migrations(dsn: str) -> list[str]:
    """Return the names applied by this run."""

    applied: list[str] = []
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        done = {row[0] for row in connection.execute("SELECT name FROM schema_migrations")}
        for path in sorted(MIGRATIONS.glob("*.sql")):
            if path.name in done:
                continue
            # The files are written to be safe to repeat, so a failure between
            # applying and recording is repaired by the next run.
            connection.execute(path.read_text(encoding="utf-8"))
            connection.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,))
            applied.append(path.name)
    return applied


def main() -> int:
    applied = apply_migrations(_dsn())
    with SessionLocal() as db:
        inserted, updated = seed_universe(db)
        bars = db.scalar(select(func.count()).select_from(MarketBar)) or 0
        if not bars:
            _, bars = seed_bars(db)
    print(
        f"database ready: {len(applied)} migrations applied; "
        f"{inserted} instruments added, {updated} updated; {bars} demo price bars present"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
