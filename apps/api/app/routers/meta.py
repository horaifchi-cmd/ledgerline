"""Service metadata: what this build can and cannot claim."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ledgerline_analytics.config import ENGINE_VERSION, METHOD_VERSION

from ..db import get_db
from ..loaders import fixture_as_of
from ..providers import get_provider
from ..providers.instruments import REFERENCE_FILE
from ..repositories import instruments as repo
from ..schemas import MetaOut, ProviderStateOut

router = APIRouter(tags=["meta"])

DISCLAIMER = (
    "Synthetic fixture data for interface development. Not live market data, "
    "not a recommendation, and not investment advice."
)


@router.get("/meta", response_model=MetaOut)
def meta(db: Session = Depends(get_db)) -> MetaOut:
    provider = get_provider().status()
    return MetaOut(
        asOf=fixture_as_of(),
        source="fixture",
        label="Synthetic sample",
        disclaimer=DISCLAIMER,
        engineConnected=True,
        engineVersion=ENGINE_VERSION,
        methodVersion=METHOD_VERSION,
        universeSize=repo.count_active(db),
        provider=ProviderStateOut.from_status(provider),
    )


@router.get("/meta/universe", response_model=dict)
def universe_info() -> dict:
    return {
        "referenceFile": REFERENCE_FILE.name,
        "assetClasses": ["Stock", "ETF"],
        "exchanges": ["NASDAQ", "NYSE", "NYSE Arca"],
        "note": "Symbol reference data only. No prices are stored or served here.",
    }
