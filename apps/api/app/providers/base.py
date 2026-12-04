"""Market-data provider seam.

Two things are deliberately separate:

* the **instrument universe** (symbol, name, exchange, asset class), which is
  reference data and is seeded into PostgreSQL; and
* **bars and quotes**, which need a redistribution licence before any commercial
  display (decision D1, still open).

The default provider is unconfigured: it advertises no quote capability, so the
API and UI can never label a price as live while no contract exists.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, runtime_checkable

from ..schemas import ProviderStatus


@dataclass(frozen=True)
class SeedInstrument:
    symbol: str
    name: str
    exchange: str
    type: str
    sector: str | None = None
    industry: str | None = None
    currency: str = "USD"


@dataclass(frozen=True)
class Bar:
    ts: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int


@runtime_checkable
class MarketDataProvider(Protocol):
    name: str

    def status(self) -> ProviderStatus: ...

    def universe(self) -> list[SeedInstrument]: ...

    def bars(self, symbol: str, timeframe: str, limit: int) -> list[Bar]: ...


class UnconfiguredProvider:
    """The only provider wired in the M3 fixture build."""

    name = "none"

    def status(self) -> ProviderStatus:
        return ProviderStatus(
            configured=False,
            name=self.name,
            capabilities=(),
            note=(
                "No licensed market-data vendor is connected. Symbol reference data "
                "is seeded from the checked-in universe; prices and bars are synthetic."
            ),
            bars="fixture-synthetic",
        )

    def universe(self) -> list[SeedInstrument]:
        return []

    def bars(self, symbol: str, timeframe: str, limit: int) -> list[Bar]:
        raise NotImplementedError("no market-data provider is configured")


def get_provider() -> MarketDataProvider:
    """Return the configured provider.

    Only the unconfigured provider exists today. The factory checks for
    configured credentials and refuses to construct anything that would imply a
    licence we do not hold.
    """
    if os.environ.get("MARKET_DATA_PROVIDER"):
        raise RuntimeError(
            "MARKET_DATA_PROVIDER is set but no licensed adapter is implemented. "
            "Add the adapter in apps/api/app/providers/ only after the redistribution "
            "right in decision D1 is signed."
        )
    return UnconfiguredProvider()
