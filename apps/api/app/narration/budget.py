"""Monthly spend guard for model narration.

Every billed completion is written to ai_spend in its own transaction, whether
or not its note later passes validation. Before a new call, this calendar
month's total (UTC) is compared with AI_MONTHLY_BUDGET_USD. It fails closed:
without token prices, or without a readable spend table, no call is made.

The check precedes the call, so the request that crosses the line, and requests
already in flight, can overshoot by their own cost. A call that times out
returns no usage and cannot be recorded.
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
        self._priced = (
            settings.ai_input_cost_per_million_usd is not None
            and settings.ai_output_cost_per_million_usd is not None
        )
        self._session_factory = session_factory
        self._clock = clock

    def spent_this_month(self) -> Decimal:
        start = self._clock().astimezone(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        end = start.replace(year=start.year + (start.month == 12), month=start.month % 12 + 1)
        with self._session_factory() as db:
            total = db.scalar(
                select(func.coalesce(func.sum(AiSpend.cost_usd), 0)).where(
                    AiSpend.created_at >= start, AiSpend.created_at < end
                )
            )
        return Decimal(total or 0)

    def blocked(self) -> str | None:
        """Return the reason no call may be made, or None when it may."""

        if self._budget is None:
            return None
        if not self._priced:
            logger.warning("narration blocked: a monthly budget is set but token prices are not")
            return "budget_unpriced"
        try:
            spent = self.spent_this_month()
        except SQLAlchemyError:
            logger.error("narration blocked: model spend could not be read")
            return "budget_unreadable"
        if spent >= Decimal(str(self._budget)):
            logger.warning("narration blocked: monthly budget of %s USD reached (spent %s)", self._budget, spent)
            return "monthly_budget"
        return None

    def record(self, provider: str, completion: ProviderResult) -> bool:
        """Persist one billed completion. False means further calls are unsafe."""

        if completion.cost_usd is None:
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
                        cost_usd=Decimal(completion.cost_usd),
                        created_at=self._clock(),
                    )
                )
                db.commit()
        except SQLAlchemyError:
            logger.error("model spend of %s USD could not be recorded", completion.cost_usd)
            return self._budget is None
        return True
