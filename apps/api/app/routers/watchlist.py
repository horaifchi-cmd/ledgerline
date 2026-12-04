"""The signed-in user's watchlist.

Authorization model: every query is filtered by the session's user id. The
watchlist id is never accepted from the client, so there is no object-level
authorization gap to get wrong.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..cache import TokenBucket
from ..db import get_db
from ..dependencies import CurrentAccount, current_account
from ..models import Instrument, Watchlist, WatchlistItem
from ..repositories import instruments as instrument_repo
from ..repositories import users
from ..quotes import latest_quotes
from ..schemas import InstrumentOut, WatchlistAdd, WatchlistOut, WatchlistReorder, WatchlistRow

router = APIRouter(tags=["watchlist"])

watchlist_bucket = TokenBucket(capacity=60, refill_per_second=1)


def _serialize(db: Session, account: CurrentAccount, watchlist: Watchlist | None) -> WatchlistOut:
    limit = account.account.entitlement.max_watchlist
    if watchlist is None:
        return WatchlistOut(id="", name="Default", limit=limit, items=[])
    entries = users.watchlist_items(watchlist)
    quotes = latest_quotes(db, [instrument.id for _, instrument in entries])
    rows = [
        WatchlistRow(
            **InstrumentOut.from_row(instrument, quotes.get(instrument.id)).model_dump(),
            position=position,
            addedAt=item.created_at,
        )
        for position, (item, instrument) in enumerate(entries)
    ]
    return WatchlistOut(id=str(watchlist.id), name=watchlist.name, limit=limit, items=rows)


def _guard(account: CurrentAccount) -> None:
    allowed, retry_after = watchlist_bucket.consume(account.session.user_id)
    if not allowed:
        raise HTTPException(
            status_code=429,
            headers={"Retry-After": str(max(1, int(retry_after + 0.999)))},
            detail={"code": "rate_limited", "message": "Too many watchlist changes. Try again shortly."},
        )


def _load(db: Session, account: CurrentAccount, *, create: bool) -> Watchlist | None:
    return users.get_or_create_default_watchlist(db, account.account.user_id, create=create)


@router.get("/watchlist", response_model=WatchlistOut)
def get_watchlist(
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> WatchlistOut:
    return _serialize(db, account, _load(db, account, create=False))


@router.post("/watchlist/items", response_model=WatchlistOut, status_code=201)
def add_item(
    payload: WatchlistAdd,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> WatchlistOut:
    _guard(account)
    instrument = instrument_repo.by_symbol(db, payload.symbol)
    if instrument is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "instrument_not_found",
                "message": f"{payload.symbol} is not in the supported universe.",
            },
        )
    if instrument.id not in latest_quotes(db, [instrument.id]):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "provider_unmapped",
                "message": "This instrument has no verified quote mapping yet.",
            },
        )
    watchlist = _load(db, account, create=True)
    assert watchlist is not None
    existing = {item.instrument_id for item in watchlist.items}
    if instrument.id in existing:
        return _serialize(db, account, watchlist)
    limit = account.account.entitlement.max_watchlist
    if len(existing) >= limit:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "watchlist_limit",
                "message": f"Your plan allows {limit} watchlist names.",
                "limit": limit,
            },
        )
    try:
        db.add(
            WatchlistItem(
                watchlist_id=watchlist.id,
                instrument_id=instrument.id,
                position=len(existing),
            )
        )
        users.audit(db, account.account.user_id, "watchlist.add", "instrument", instrument.symbol)
        db.commit()
        db.expire_all()
    except IntegrityError:
        db.rollback()
        db.expire_all()
    refreshed = _load(db, account, create=False)
    return _serialize(db, account, refreshed)


@router.delete("/watchlist/items/{symbol}", response_model=WatchlistOut)
def remove_item(
    symbol: str,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> WatchlistOut:
    _guard(account)
    watchlist = _load(db, account, create=False)
    if watchlist is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "item_not_found", "message": "That symbol is not on your watchlist."},
        )
    upper = symbol.strip().upper()
    target = next(
        (item for item, instrument in users.watchlist_items(watchlist) if instrument.symbol == upper),
        None,
    )
    if target is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "item_not_found", "message": "That symbol is not on your watchlist."},
        )
    db.delete(target)
    users.audit(db, account.account.user_id, "watchlist.remove", "instrument", upper)
    db.commit()
    db.expire_all()
    return _serialize(db, account, _load(db, account, create=False))


@router.put("/watchlist/order", response_model=WatchlistOut)
def reorder(
    payload: WatchlistReorder,
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> WatchlistOut:
    _guard(account)
    watchlist = _load(db, account, create=False)
    if watchlist is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "watchlist_empty", "message": "There is nothing to reorder yet."},
        )
    current = {instrument.symbol: item for item, instrument in users.watchlist_items(watchlist)}
    requested = payload.symbols
    if set(requested) != set(current):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "order_mismatch",
                "message": "Send every symbol on the watchlist exactly once.",
            },
        )
    ids_by_symbol = {
        row.symbol: row.id
        for row in db.scalars(select(Instrument).where(Instrument.symbol.in_(requested))).all()
    }
    for position, symbol in enumerate(requested):
        db.execute(
            update(WatchlistItem)
            .where(
                WatchlistItem.watchlist_id == watchlist.id,
                WatchlistItem.instrument_id == ids_by_symbol[symbol],
            )
            .values(position=position)
        )
    users.audit(db, account.account.user_id, "watchlist.reorder", "watchlist", str(watchlist.id))
    db.commit()
    db.expire_all()
    return _serialize(db, account, _load(db, account, create=False))


@router.delete("/watchlist/items", response_model=WatchlistOut)
def clear(
    account: CurrentAccount = Depends(current_account),
    db: Session = Depends(get_db),
) -> WatchlistOut:
    _guard(account)
    watchlist = _load(db, account, create=False)
    if watchlist is not None:
        db.execute(delete(WatchlistItem).where(WatchlistItem.watchlist_id == watchlist.id))
        users.audit(db, account.account.user_id, "watchlist.clear", "watchlist", str(watchlist.id))
        db.commit()
        db.expire_all()
    return _serialize(db, account, _load(db, account, create=False))
