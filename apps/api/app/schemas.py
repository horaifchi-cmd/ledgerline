"""Response and request models. This is the wire contract the web app codes against."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator

from .timeframes import DEPTHS, TIMEFRAMES


class InstrumentOut(BaseModel):
    symbol: str
    name: str
    exchange: str
    type: Literal["Stock", "ETF"]
    sector: str | None = None
    industry: str | None = None
    currency: str
    price: float | None = None
    previousClose: float | None = None
    quoteAsOf: datetime | None = None
    changePct: float | None = None
    marketCap: float | None = None
    avgVolume: int | None = None
    delayed: bool = True
    dataStatus: Literal["fixture", "unavailable"] = "unavailable"
    provider: str = "none"
    selectable: bool = False

    @classmethod
    def from_row(cls, row: object, quote: object | None) -> InstrumentOut:
        """quote comes from quotes.latest_quotes: the single source for prices."""

        from .quotes import reference_for

        reference = reference_for(row.symbol)
        return cls(
            symbol=row.symbol,
            name=row.name,
            exchange=row.exchange,
            type=row.type,
            sector=row.sector,
            industry=row.industry,
            currency=row.currency,
            price=quote.price if quote else None,
            previousClose=quote.previous_close if quote else None,
            changePct=quote.change_pct if quote else None,
            quoteAsOf=quote.as_of if quote else None,
            marketCap=reference.market_cap if reference and quote else None,
            avgVolume=quote.avg_volume if quote else None,
            dataStatus="fixture" if quote else "unavailable",
            provider="fixture" if quote else "none",
            selectable=quote is not None,
        )


class SearchResponse(BaseModel):
    items: list[InstrumentOut]
    total: int
    query: str
    universe: str
    cacheHit: bool = False


class EntitlementsOut(BaseModel):
    plan: Literal["free", "pro", "elite"]
    creditsPerPeriod: int
    maxWatchlist: int
    historyMonths: int
    historyDays: int = 30
    copilotMessages: int = 0
    timeframes: list[str]
    depths: list[str]
    advancedDepth: bool
    export: bool


class AccountDeletion(BaseModel):
    confirm: str = Field(max_length=254)


class ProfileOut(BaseModel):
    timezone: str
    defaultTimeframe: str
    defaultDepth: str
    riskPerTrade: float | None
    maxPositionPct: float
    updatedAt: datetime

    @classmethod
    def from_row(cls, row: object) -> ProfileOut:
        return cls(
            timezone=row.timezone,
            defaultTimeframe=row.default_timeframe,
            defaultDepth=row.default_depth,
            riskPerTrade=float(row.risk_per_trade) if row.risk_per_trade is not None else None,
            maxPositionPct=float(row.max_position_pct),
            updatedAt=row.updated_at,
        )


class MeResponse(BaseModel):
    user: dict
    entitlements: EntitlementsOut
    profile: ProfileOut


class UsageOut(BaseModel):
    plan: str
    creditsTotal: int
    creditsUsed: int
    creditsRemaining: int
    copilotUsed: int = 0
    copilotLimit: int = 0
    analysesThisMonth: int
    resetAt: datetime


class WatchlistRow(InstrumentOut):
    position: int
    addedAt: datetime


class WatchlistOut(BaseModel):
    id: str
    name: str
    limit: int
    items: list[WatchlistRow]


class WatchlistAdd(BaseModel):
    symbol: Annotated[str, Field(min_length=1, max_length=16)]

    @field_validator("symbol")
    @classmethod
    def normalize(cls, value: str) -> str:
        symbol = value.strip().upper()
        if not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,9}", symbol):
            raise ValueError("invalid symbol")
        return symbol


class WatchlistReorder(BaseModel):
    symbols: Annotated[list[str], Field(min_length=1, max_length=500)]

    @field_validator("symbols")
    @classmethod
    def no_duplicates(cls, value: list[str]) -> list[str]:
        normalized = [raw.strip().upper() for raw in value]
        if len(set(normalized)) != len(normalized):
            raise ValueError("duplicate symbols")
        return normalized


class ProfilePatch(BaseModel):
    timezone: str | None = None
    defaultTimeframe: Literal["1D", "4H", "1H", "30m", "15m"] | None = None
    defaultDepth: Literal["basic", "deep", "advanced"] | None = None
    riskPerTrade: float | None = Field(default=None, gt=0, le=10_000_000)
    maxPositionPct: float | None = Field(default=None, gt=0, le=100)
    clearRiskPerTrade: bool = False

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("unsupported timezone") from None
        return value


class AnalysisRowOut(BaseModel):
    title: str
    deletedAt: datetime | None = None
    updatedAt: datetime
    latestVersion: int = 1
    id: str
    symbol: str
    name: str
    depth: str
    timeframe: str
    status: str
    createdAt: datetime

    @classmethod
    def from_row(cls, row: object, latest_version: int = 1) -> AnalysisRowOut:
        return cls(
            id=str(row.id),
            symbol=row.instrument.symbol,
            name=row.instrument.name,
            depth=row.depth,
            timeframe=row.timeframe,
            status=row.status,
            title=row.title or f"{row.instrument.symbol} {row.timeframe} {row.depth}",
    deletedAt=row.deleted_at,
    updatedAt=row.updated_at or row.created_at,
    latestVersion=latest_version,
    createdAt=row.created_at,
        )


class AnalysisCreate(BaseModel):
    symbol: Annotated[str, Field(min_length=1, max_length=16)]
    timeframe: Literal["1D", "4H", "1H", "30m", "15m"] | None = None
    depth: Literal["basic", "deep", "advanced"] | None = None

    @field_validator("symbol")
    @classmethod
    def normalize(cls, value: str) -> str:
        symbol = value.strip().upper()
        if not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,9}", symbol):
            raise ValueError("invalid symbol")
        return symbol


class AnalysisEvidenceOut(BaseModel):
    id: str
    type: str
    value: dict[str, Any]
    source: str
    observedAt: datetime
    quality: str


class AnalysisSectionOut(BaseModel):
    key: str
    title: str
    body: str
    status: str
    evidenceIds: list[str]
    ordinal: int


class CopilotAsk(BaseModel):
    question: Annotated[str, Field(min_length=3, max_length=300)]

    @field_validator("question")
    @classmethod
    def clean_question(cls, value: str) -> str:
        text = " ".join(value.split())
        if len(text) < 3:
            raise ValueError("question too short")
        return text


class CopilotAnswerOut(BaseModel):
    analysisId: str
    intent: str
    answer: str
    evidenceIds: list[str]
    limitations: list[str]
    mode: Literal["deterministic"]
    provider: str
    disclaimer: str


class AnalysisDetailOut(BaseModel):
    title: str
    updatedAt: datetime
    deletedAt: datetime | None = None
    versions: list["AnalysisVersionOut"] = []
    notes: list["AnalysisNoteOut"] = []
    id: str
    symbol: str
    name: str
    exchange: str
    timeframe: str
    timeframeLabel: str
    depth: str
    status: str
    dataAsOf: datetime | None
    createdAt: datetime
    completedAt: datetime | None
    engineVersion: str
    methodVersion: str
    reportSchemaVersion: str | None
    inputHash: str
    outputHash: str | None
    promptVersion: str | None = None
    model: str | None = None
    narrativeStatus: str | None = None
    report: dict[str, Any]
    sections: list[AnalysisSectionOut]
    evidence: list[AnalysisEvidenceOut]
    creditsCharged: int = 0
    idempotentReplay: bool = False


class AnalysisVersionOut(BaseModel):
    version: int
    status: str
    depth: str
    timeframe: str
    dataAsOf: datetime | None
    createdAt: datetime
    engineVersion: str
    methodVersion: str | None = None
    reportSchemaVersion: str | None
    promptVersion: str | None
    model: str | None
    narrativeStatus: str | None
    inputHash: str
    outputHash: str | None
    sectionCount: int = 0
    evidenceCount: int = 0

class AnalysisNoteOut(BaseModel):
    id: str
    body: str
    version: int
    createdAt: datetime

class AnalysisNoteCreate(BaseModel):
    body: Annotated[str, Field(min_length=1, max_length=4000)]

    @field_validator("body")
    @classmethod
    def normalize(cls, value: str) -> str:
        text = " ".join(value.split())
        if not text:
            raise ValueError("note is empty")
        return text

class AnalysisNoteListOut(BaseModel):
    items: list[AnalysisNoteOut]

class AnalysisPatch(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=120)]

    @field_validator("title")
    @classmethod
    def normalize(cls, value: str) -> str:
        text = " ".join(value.split())
        if not text:
            raise ValueError("title is empty")
        return text

class AnalysisHistoryOut(BaseModel):
    items: list[AnalysisRowOut]
    nextCursor: str | None
    total: int
    limit: int
    includeDeleted: bool

class AnalysisRegenerate(BaseModel):
    timeframe: Literal["1D", "4H", "1H", "30m", "15m"] | None = None
    depth: Literal["basic", "deep", "advanced"] | None = None
    idempotencyKey: Annotated[str, Field(min_length=8, max_length=200)] | None = None

class AnalysisCompareSectionOut(BaseModel):
    key: str
    title: str
    before: str | None
    after: str | None

class AnalysisCompareEvidenceChangeOut(BaseModel):
    evidenceId: str
    before: dict[str, Any] | None
    after: dict[str, Any] | None

class AnalysisCompareOut(BaseModel):
    analysisId: str
    title: str
    fromVersion: int
    toVersion: int
    fromCreatedAt: datetime
    toCreatedAt: datetime
    changed: bool
    sections: list[AnalysisCompareSectionOut]
    evidenceAdded: list[dict[str, Any]]
    evidenceRemoved: list[dict[str, Any]]
    evidenceChanged: list[AnalysisCompareEvidenceChangeOut]

class AnalysisPreviewOut(BaseModel):
    symbol: str
    name: str
    exchange: str
    timeframe: str
    timeframeLabel: str
    depth: str
    status: str
    dataAsOf: datetime | None
    engineVersion: str
    methodVersion: str
    reportSchemaVersion: str | None
    inputHash: str
    outputHash: str | None
    report: dict[str, Any]
    sections: list[AnalysisSectionOut]
    evidence: list[AnalysisEvidenceOut]
    creditsRequired: int
    disclaimer: str


@dataclass(frozen=True)
class ProviderStatus:
    configured: bool
    name: str
    capabilities: tuple[str, ...]
    note: str
    bars: str = "none"


class ProviderStateOut(BaseModel):
    configured: bool
    name: str
    capabilities: list[str]
    note: str
    quotes: bool
    bars: str

    @classmethod
    def from_status(cls, status: ProviderStatus) -> ProviderStateOut:
        return cls(
            configured=status.configured,
            name=status.name,
            capabilities=list(status.capabilities),
            note=status.note,
            quotes=status.configured and "quotes" in status.capabilities,
            bars=status.bars,
        )


class BarPointOut(BaseModel):
    t: datetime
    o: float
    h: float
    l: float
    c: float
    v: int


class BarProvenanceOut(BaseModel):
    provider: str
    source: str
    label: str
    adjusted: bool
    delayed: bool
    asOf: datetime
    ingestedAt: datetime | None = None
    note: str


class BarFreshnessOut(BaseModel):
    status: Literal["synthetic", "delayed", "stale", "unknown"]
    label: str
    asOf: datetime
    ageSeconds: int | None = None


class BarsResponse(BaseModel):
    symbol: str
    timeframe: Literal["1D", "4H", "1H", "30m", "15m"]
    status: Literal["ok", "insufficient_history"]
    count: int
    required: int
    bars: list[BarPointOut]
    provenance: BarProvenanceOut
    freshness: BarFreshnessOut
    cacheHit: bool = False


class MetaOut(BaseModel):
    asOf: str
    source: str
    label: str
    disclaimer: str
    engineConnected: bool = True
    engineVersion: str
    methodVersion: str
    universeSize: int
    provider: ProviderStateOut


__all__ = [
    "DEPTHS",
    "TIMEFRAMES",
    "AnalysisCreate",
    "AnalysisDetailOut",
    "AnalysisEvidenceOut",
    "AnalysisPreviewOut",
    "AnalysisRowOut",
    "AnalysisSectionOut",
    "BarFreshnessOut",
    "BarPointOut",
    "BarProvenanceOut",
    "BarsResponse",
    "EntitlementsOut",
    "InstrumentOut",
    "MeResponse",
    "MetaOut",
    "ProfileOut",
    "ProfilePatch",
    "ProviderStateOut",
    "ProviderStatus",
    "SearchResponse",
    "UsageOut",
    "WatchlistAdd",
    "WatchlistOut",
    "WatchlistReorder",
    "WatchlistRow",
]
