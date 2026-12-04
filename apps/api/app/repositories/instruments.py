"""Instrument reads against the PostgreSQL universe."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from ..cache import TTLCache
from ..models import Instrument

SEARCH_TTL_SECONDS = 30.0
SEARCH_CACHE_SIZE = 256
MAX_TERM_LENGTH = 80

# A short cache absorbs keystroke-rate repeats without adding a dependency.
_search_cache: TTLCache[tuple[str, str, int], SearchResult] = TTLCache(
    max_entries=SEARCH_CACHE_SIZE, ttl_seconds=SEARCH_TTL_SECONDS
)

TYPE_FILTERS = {"all": None, "stock": "Stock", "etf": "ETF"}


@dataclass(frozen=True)
class SearchResult:
    items: list[Instrument]
    total: int
    cache_hit: bool = False


def invalidate() -> None:
    _search_cache.clear()


def normalize_term(term: str) -> str:
    return " ".join(term.replace("%", " ").replace("_", " ").split())[:MAX_TERM_LENGTH]


def search(db: Session, term: str, instrument_type: str = "all", limit: int = 50) -> SearchResult:
    clean = normalize_term(term)
    key = (clean.lower(), instrument_type, limit)
    cached = _search_cache.get(key)
    if cached is not None:
        return SearchResult(items=cached.items, total=cached.total, cache_hit=True)

    stmt = select(Instrument).where(Instrument.is_active.is_(True))
    type_value = TYPE_FILTERS.get(instrument_type)
    if type_value is not None:
        stmt = stmt.where(Instrument.type == type_value)

    if clean:
        pattern = f"%{clean}%"
        prefix = f"{clean.lower()}%"
        stmt = stmt.where(
            or_(
                Instrument.symbol.ilike(pattern),
                Instrument.name.ilike(pattern),
                Instrument.sector.ilike(pattern),
                Instrument.industry.ilike(pattern),
            )
        ).order_by(
            case(
                (Instrument.symbol.ilike(prefix), 0),
                (Instrument.name.ilike(prefix), 1),
                (Instrument.symbol.ilike(pattern), 2),
                else_=3,
            ),
            Instrument.symbol,
        )
    else:
        stmt = stmt.order_by(Instrument.symbol)

    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    result = SearchResult(items=list(db.scalars(stmt.limit(limit)).all()), total=total, cache_hit=False)
    _search_cache.set(key, result)
    return result


def by_symbol(db: Session, symbol: str) -> Instrument | None:
    return db.scalar(
        select(Instrument).where(
            Instrument.symbol == symbol.strip().upper(),
            Instrument.is_active.is_(True),
        )
    )


def by_ids(db: Session, ids: list[int]) -> dict[int, Instrument]:
    if not ids:
        return {}
    rows = db.scalars(select(Instrument).where(Instrument.id.in_(ids))).all()
    return {row.id: row for row in rows}

def count_active(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count(Instrument.id)).where(Instrument.is_active.is_(True))
        )
        or 0
    )
