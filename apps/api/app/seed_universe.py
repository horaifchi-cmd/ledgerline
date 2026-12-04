"""Seed the instrument universe.

Source of truth for the M2 universe is the checked-in reference file
packages/fixtures/instruments.json, restricted to the fields the database owns.
Seeding is idempotent: it upserts on symbol and never deletes rows, so removing a
name from the file deactivates nothing silently in production code paths.

Run: .venv/bin/python -m app.seed_universe
"""

from __future__ import annotations

import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import SessionLocal
from .models import Instrument
from .providers.instruments import reference_universe


def seed(db: Session, *, create: bool = True) -> tuple[int, int]:
    """Return (inserted, updated)."""
    entries = reference_universe()
    existing = {row.symbol: row for row in db.scalars(select(Instrument)).all()}
    inserted = updated = 0
    for entry in entries:
        row = existing.get(entry.symbol)
        if row is None:
            if not create:
                continue
            db.add(
                Instrument(
                    symbol=entry.symbol,
                    name=entry.name,
                    exchange=entry.exchange,
                    type=entry.type,
                    sector=entry.sector,
                    industry=entry.industry,
                    currency=entry.currency,
                    is_active=True,
                )
            )
            inserted += 1
            continue
        changed = (
            row.name != entry.name
            or row.exchange != entry.exchange
            or row.type != entry.type
            or row.sector != entry.sector
            or row.industry != entry.industry
        )
        if changed:
            row.name = entry.name
            row.exchange = entry.exchange
            row.type = entry.type
            row.sector = entry.sector
            row.industry = entry.industry
            updated += 1
    db.commit()
    return inserted, updated


def main() -> int:
    with SessionLocal() as db:
        inserted, updated = seed(db)
    print(f"seeded instruments: {inserted} inserted, {updated} updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
