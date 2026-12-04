"""Persist deterministic fixture OHLCV bars into PostgreSQL.

Development only. A licensed adapter replaces this module after D1; the table
shape and read path stay the same. Upserts are idempotent on
(instrument_id, timeframe, ts).
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .models import Instrument, MarketBar
from .providers.fixture_bars import FIXTURE_SOURCE, generate_bars
from .quotes import reference_for
from .timeframes import TIMEFRAMES

BAR_LIMIT = 300


def seed(db: Session, *, limit: int = BAR_LIMIT) -> tuple[int, int]:
    """Return (instruments, bars) written. Re-running updates in place."""
    instruments = list(db.scalars(select(Instrument).where(Instrument.is_active.is_(True))).all())
    written = 0
    for instrument in instruments:
        quote = reference_for(instrument.symbol)
        if quote is None:
            continue
        for timeframe in TIMEFRAMES:
            bars = generate_bars(
                instrument.symbol,
                timeframe,
                quote.price,
                quote.avg_volume,
                limit=limit,
            )
            if not bars:
                continue
            rows = [
                {
                    "instrument_id": instrument.id,
                    "timeframe": timeframe,
                    "ts": bar.ts,
                    "open": bar.open,
                    "high": bar.high,
                    "low": bar.low,
                    "close": bar.close,
                    "volume": bar.volume,
                    "source": FIXTURE_SOURCE,
                    "adjusted": True,
                }
                for bar in bars
            ]
            statement = insert(MarketBar).values(rows)
            statement = statement.on_conflict_do_update(
                index_elements=[MarketBar.instrument_id, MarketBar.timeframe, MarketBar.ts],
                set_={
                    "open": statement.excluded.open,
                    "high": statement.excluded.high,
                    "low": statement.excluded.low,
                    "close": statement.excluded.close,
                    "volume": statement.excluded.volume,
                    "source": statement.excluded.source,
                    "adjusted": statement.excluded.adjusted,
                    "ingested_at": func.now(),
                },
            )
            db.execute(statement)
            written += len(rows)
    db.commit()
    # The read repository caches series for 30s; a re-seed must not leave a
    # previous snapshot in front of freshly written rows.
    from .repositories import bars as bars_repo

    bars_repo.invalidate()
    return len(instruments), written


def main() -> int:
    from .db import SessionLocal

    with SessionLocal() as db:
        instruments, bars = seed(db)
    print(f"seeded {bars} fixture bars across {instruments} instruments")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
