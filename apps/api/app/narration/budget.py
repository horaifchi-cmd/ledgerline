"""Monthly spend guard for model narration.

Every billed completion is written to ai_spend in its own transaction, whether
or not its note later passes validation. Before a new call, this calendar
month's total (UTC) is compared with AI_MONTHLY_BUDGET_USD, and its row count
with AI_MONTHLY_REQUEST_LIMIT. A free provider (AI_FREE_TIER, or both rates 0)
costs $0, so the request count is what bounds it. It fails closed:
without token prices, or without a readable spend table, no call is made.

The check precedes the call, so the request that crosses the line, and requests
already in flight, can overshoot by their own cost. A failed or timed-out call has no
usage; it is counted at $0 only when a request limit applies.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
import logging

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..config import Settings
from ..db import SessionLocal
from ..models import AiSpend
from .provider import ProviderResult

logger = logging.getLogger("ledgerline.narration")


class SpendGuard:
    def __init__(
        self,
        settings: Settings,
        *,
        session_factory: Callable[[], Session] = SessionLocal,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._budget = settings.ai_monthly_budget_usd
        self._request_limit = settings.ai_monthly_request_limit
        self._priced = (
            settings.ai_input_cost_per_million_usd is not None
            and settings.ai_output_cost_per_million_usd is not None
        )
        self._free = (
            settings.ai_input_cost_per_million_usd == 0 and settings.ai_output_cost_per_million_usd == 0
        )
        self._session_factory = session_factory
        self._clock = clock

    def _month(self) -> tuple[datetime, datetime]:
        start = self._clock().astimezone(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        return start, start.replace(year=start.year + (start.month == 12), month=start.month % 12 + 1)

    def _this_month(self, column):
        start, end = self._month()
        with self._session_factory() as db:
            return db.scalar(select(column).where(AiSpend.created_at >= start, AiSpend.created_at < end))

    def spent_this_month(self) -> Decimal:
        return Decimal(self._this_month(func.coalesce(func.sum(AiSpend.cost_usd), 0)) or 0)

    def requests_this_month(self) -> int:
        return int(self._this_month(func.count(AiSpend.id)) or 0)

    def blocked(self) -> str | None:
        """Return the reason no call may be made, or None when it may."""

        if self._budget is None and self._request_limit is None:
            return None
        if self._budget is not None and not self._priced:
            logger.warning(
                "narration blocked: a monthly budget is set but token prices are not "
                "(set both rates, or AI_FREE_TIER=true for a free provider)"
            )
            return "budget_unpriced"
        try:
            if self._request_limit is not None:
                used = self.requests_this_month()
                if used >= self._request_limit:
                    logger.warning("narration blocked: monthly limit of %s model calls reached", self._request_limit)
                    return "monthly_request_limit"
            if self._budget is not None:
                spent = self.spent_this_month()
                # A budget of 0 still lets a provider priced at 0 run.
                free = self._free and self._request_limit is not None
                if spent >= Decimal(str(self._budget)) and not (free and spent == 0):
                    logger.warning("narration blocked: monthly budget of %s USD reached (spent %s)", self._budget, spent)
                    return "monthly_budget"
        except SQLAlchemyError:
            logger.error("narration blocked: model usage could not be read")
            return "budget_unreadable"
        return None

    def record_failure(self, provider: str, model: str) -> None:
        """Count a call that returned nothing, when calls are being counted."""

        if self._request_limit is None:
            return
        try:
            with self._session_factory() as db:
                db.add(AiSpend(provider=provider, model=model, cost_usd=Decimal(0), created_at=self._clock()))
                db.commit()
        except SQLAlchemyError:
            logger.error("a failed model call could not be counted")

    def record(self, provider: str, completion: ProviderResult) -> bool:
        """Persist one completion. False means further calls are unsafe."""

        cost = completion.cost_usd
        if cost is None and self._free:
            cost = "0"
        if cost is None:
            self.record_failure(provider, completion.model)
            if self._budget is None:
                return True
            logger.error("a model call returned no priced usage; it is missing from the monthly total")
            return False
        try:
            with self._session_factory() as db:
                db.add(
                    AiSpend(
                        provider=provider,
                        model=completion.model,
                        input_tokens=completion.input_tokens,
                        output_tokens=completion.output_tokens,
                        cost_usd=Decimal(cost),
                        created_at=self._clock(),
                    )
                )
                db.commit()
        except SQLAlchemyError:
            logger.error("model usage of %s USD could not be recorded", cost)
            return self._budget is None and self._request_limit is None
        return True
