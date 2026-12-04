"""Monthly spend guard against a real spend table. Rows are dated in 2099."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
import json
import logging

import pytest
from sqlalchemy import delete

from app.config import settings
from app.db import SessionLocal
from app.models import AiSpend
from app.narration import generate_narrative
from app.narration.budget import SpendGuard
from tests.test_narration import FakeProvider, _report, _valid_payload

NOW = datetime(2099, 3, 15, 12, tzinfo=UTC)
CONFIG = replace(
    settings,
    ai_monthly_budget_usd=0.0015,
    ai_input_cost_per_million_usd=2.0,
    ai_output_cost_per_million_usd=10.0,
    ai_max_cost_usd=None,
)


@pytest.fixture(autouse=True)
def clean_spend():
    def wipe() -> None:
        with SessionLocal() as db:
            db.execute(delete(AiSpend).where(AiSpend.created_at >= datetime(2099, 1, 1, tzinfo=UTC)))
            db.commit()

    wipe()
    yield
    wipe()


def _guard(config=CONFIG, now: datetime = NOW) -> SpendGuard:
    return SpendGuard(config, clock=lambda: now)


def _run(provider, config=CONFIG, now: datetime = NOW):
    return generate_narrative(_report(), provider=provider, settings=config, guard=_guard(config, now))


def test_calls_stop_once_the_month_is_spent(caplog: pytest.LogCaptureFixture) -> None:
    provider = FakeProvider([json.dumps(_valid_payload())])
    assert _run(provider).status == "ok"
    assert _run(provider).status == "ok"
    assert _guard().spent_this_month() == Decimal("0.002")
    with caplog.at_level(logging.WARNING):
        blocked = _run(provider)
    assert blocked.status == "unavailable"
    assert blocked.narrative["reason"]["code"] == "monthly_budget"
    assert blocked.narrative["attempts"] == 0
    assert len(provider.calls) == 2
    assert "monthly budget" in caplog.text


def test_a_new_month_starts_from_zero() -> None:
    provider = FakeProvider([json.dumps(_valid_payload())])
    _run(provider)
    _run(provider)
    assert _run(provider, now=datetime(2099, 4, 1, tzinfo=UTC)).status == "ok"


def test_rejected_notes_still_count_and_can_stop_the_repair() -> None:
    provider = FakeProvider(["not json", json.dumps(_valid_payload())])
    config = replace(CONFIG, ai_monthly_budget_usd=0.001)
    result = _run(provider, config)
    assert result.narrative["reason"]["code"] == "validation_failed"
    assert len(provider.calls) == 1
    assert _guard(config).spent_this_month() == Decimal("0.001")


def test_budget_without_prices_makes_no_call() -> None:
    provider = FakeProvider([json.dumps(_valid_payload())])
    result = _run(provider, replace(CONFIG, ai_input_cost_per_million_usd=None))
    assert result.narrative["reason"]["code"] == "budget_unpriced"
    assert provider.calls == []


def test_zero_budget_makes_no_call() -> None:
    provider = FakeProvider([json.dumps(_valid_payload())])
    assert _run(provider, replace(CONFIG, ai_monthly_budget_usd=0.0)).narrative["reason"]["code"] == "monthly_budget"
    assert provider.calls == []
