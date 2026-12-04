"""Instrument discovery and lookup."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..cache import TokenBucket
from ..db import get_db
from ..dependencies import CurrentAccount, current_account
from ..repositories import bars as bars_repo
from ..quotes import latest_quotes
from ..repositories import instruments as repo
from ..schemas import (
    BarFreshnessOut,
    BarPointOut,
    BarProvenanceOut,
    BarsResponse,
    InstrumentOut,
    SearchResponse,
)
from ..timeframes import REQUIRED_BARS

router = APIRouter(tags=["instruments"])

# 60 searches/minute per account; cached responses still count, so a loop cannot
# use the cache as an unmetered oracle.
search_bucket = TokenBucket(capacity=60, refill_per_second=1)
bars_bucket = TokenBucket(capacity=60, refill_per_second=1)


def _quoted(db: Session, rows: list) -> list[InstrumentOut]:
    quotes = latest_quotes(db, [row.id for row in rows])
    return [InstrumentOut.from_row(row, quotes.get(row.id)) for row in rows]


def _guard(account: CurrentAccount) -> None:
    _consume(search_bucket, account, "Too many searches. Try again shortly.")


def _bar_guard(account: CurrentAccount) -> None:
    _consume(bars_bucket, account, "Too many chart requests. Try again shortly.")


def _consume(bucket: TokenBucket, account: CurrentAccount, message: str) -> None:
    allowed, retry_after = bucket.consume(account.session.user_id)
    if not allowed:
        raise HTTPException(
            status_code=429,
            headers={"Retry-After": str(max(1, int(retry_after + 0.999)))},
            detail={"code": "rate_limited", "message": message},
        )


@router.get("/instruments", response_model=SearchResponse)
def search_instruments(
    q: str = Query(default="", max_length=80),
    type: Literal["all", "stock", "etf"] = "all",
    limit: int = Query(default=50, ge=1, le=100),
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> SearchResponse:
    _guard(account)
    result = repo.search(db, q, type, limit)
    return SearchResponse(
        items=_quoted(db, result.items),
        total=result.total,
        query=repo.normalize_term(q),
        universe="us-listed",
        cacheHit=result.cache_hit,
    )


@router.get("/instruments/{symbol}/bars", response_model=BarsResponse)
def get_bars(
    symbol: str,
    timeframe: Literal["1D", "4H", "1H", "30m", "15m"] = "1D",
    limit: int = Query(default=300, ge=30, le=500),
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> BarsResponse:
    _bar_guard(account)
    instrument = repo.by_symbol(db, symbol)
    if instrument is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "instrument_not_found",
                "message": f"No supported instrument {symbol.upper()!r}.",
            },
        )
    try:
        series = bars_repo.load(db, instrument.id, timeframe, limit)
    except bars_repo.BarSeriesError as error:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "bars_inconsistent",
                "message": "Stored bars mix providers or adjustment states. Nothing was estimated.",
            },
        ) from error
    if not series.bars:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "bars_unavailable",
                "message": "No bar series is loaded for that timeframe. Nothing was estimated.",
            },
        )

    as_of = series.as_of
    assert as_of is not None
    return BarsResponse(
        symbol=instrument.symbol,
        timeframe=timeframe,
        status=series.status,
        count=series.count,
        required=REQUIRED_BARS,
        bars=[
            BarPointOut(t=bar.t, o=bar.o, h=bar.h, l=bar.l, c=bar.c, v=bar.v)
            for bar in series.bars
        ],
        provenance=BarProvenanceOut(
            provider="fixture",
            source=series.source,
            label="Synthetic sample bars",
            adjusted=series.adjusted,
            delayed=True,
            asOf=as_of,
            ingestedAt=series.ingested_at,
            note=(
                "Deterministic fixture bars. No licensed market-data feed is "
                "connected; these values are not market prices."
            ),
        ),
        freshness=BarFreshnessOut(
            status="synthetic",
            label="Synthetic fixture snapshot",
            asOf=as_of,
            ageSeconds=None,
        ),
        cacheHit=series.cache_hit,
    )


@router.get("/instruments/{symbol}", response_model=InstrumentOut)
def get_instrument(
    symbol: str,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> InstrumentOut:
    row = repo.by_symbol(db, symbol)
    if row is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "instrument_not_found", "message": f"No supported instrument {symbol.upper()!r}."},
        )
    return _quoted(db, [row])[0]
