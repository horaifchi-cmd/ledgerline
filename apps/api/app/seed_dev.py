"""Apply the schema and demo data to a local database.

Idempotent: safe to rerun after editing the migration or the reference universe.
This is a development convenience only; production uses managed migrations.

Run: python -m app.seed_dev
"""

from __future__ import annotations

import sys
from pathlib import Path

import psycopg

from .config import settings
from .db import SessionLocal
from .seed_bars import seed as seed_bars
from .seed_universe import seed

ROOT = Path(__file__).resolve().parents[1]


def _dsn() -> str:
    return settings.database_url.replace("postgresql+psycopg://", "postgresql://", 1)


def apply_sql(path: Path) -> None:
    with psycopg.connect(_dsn()) as connection:
        with connection.cursor() as cursor:
            cursor.execute(path.read_text(encoding="utf-8"))


def main() -> int:
    apply_sql(ROOT / "migrations" / "0001_init.sql")
    apply_sql(ROOT / "migrations" / "0002_m6_history.sql")
    apply_sql(ROOT / "migrations" / "0003_ai_spend.sql")
    apply_sql(ROOT / "migrations" / "0004_auth.sql")
    apply_sql(ROOT / "migrations" / "0005_login_codes.sql")
    apply_sql(ROOT / "migrations" / "0006_account_deletion.sql")
    apply_sql(ROOT / "seeds" / "demo.sql")
    with SessionLocal() as db:
        inserted, updated = seed(db)
        instruments, bars = seed_bars(db)
    print(
        "local database ready: "
        f"{inserted} instruments inserted, {updated} updated, "
        f"{bars} bars across {instruments} instruments, demo account seeded"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
