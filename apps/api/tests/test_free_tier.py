"""A free provider is priced at $0 and bounded by a monthly count of calls."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
import json

import pytest
from sqlalchemy import delete

from app.config import load_settings
from app.db import SessionLocal
from app.models import AiSpend
from app.narration import generate_narrative
from app.narration.budget import SpendGuard
from app.narration.provider import OpenAICompatibleProvider, ProviderError, ProviderResult
from app.narration.status import startup_line
from tests.test_narration import FakeProvider, _report, _valid_payload

NOW = datetime(2098, 5, 10, tzinfo=UTC)


@pytest.fixture(autouse=True)
def clean_rows():
    def wipe() -> None:
        with SessionLocal() as db:
            db.execute(delete(AiSpend).where(AiSpend.created_at >= datetime(2098, 1, 1, tzinfo=UTC), AiSpend.created_at < datetime(2099, 1, 1, tzinfo=UTC)))
            db.commit()

    wipe()
    yield
    wipe()


def _config(monkeypatch, **env):
    base = {"AI_PROVIDER": "openai-compatible", "AI_API_KEY": "k", "AI_MODEL": "free-model", "AI_MONTHLY_BUDGET_USD": "30"}
    for name in ("AI_FREE_TIER", "AI_INPUT_COST_PER_MILLION_USD", "AI_OUTPUT_COST_PER_MILLION_USD", "AI_MONTHLY_REQUEST_LIMIT", "AI_MAX_COST_USD"):
        monkeypatch.delenv(name, raising=False)
    for name, value in {**base, **env}.items():
        monkeypatch.setenv(name, value)
    return load_settings()


def _run(provider, config):
    return generate_narrative(_report(), provider=provider, settings=config, guard=SpendGuard(config, clock=lambda: NOW))


class Free(FakeProvider):
    """Prices its reply with the configured rates, as the real providers do."""

    def __init__(self, config) -> None:
        super().__init__([])
        self._real = OpenAICompatibleProvider(config)

    def complete(self, *, system: str, user: str) -> ProviderResult:
        self.calls.append(user)
        return ProviderResult(json.dumps(_valid_payload()), self.model, 5000, 900, self._real._cost(5000, 900), 5, "stop")


def test_budget_without_prices_is_still_blocked(monkeypatch) -> None:
    provider = FakeProvider([json.dumps(_valid_payload())])
    result = _run(provider, _config(monkeypatch))
    assert result.narrative["reason"]["code"] == "budget_unpriced"
    assert result.narrative["provider"] == provider.name and provider.calls == []


@pytest.mark.parametrize(
    "env",
    [
        {"AI_FREE_TIER": "true"},
        {"AI_FREE_TIER": "true", "AI_MAX_COST_USD": "0.10", "AI_MONTHLY_BUDGET_USD": "0"},
        {"AI_INPUT_COST_PER_MILLION_USD": "0", "AI_OUTPUT_COST_PER_MILLION_USD": "0", "AI_MONTHLY_REQUEST_LIMIT": "5"},
    ],
)
def test_free_provider_runs_at_zero_cost(monkeypatch, env) -> None:
    config = _config(monkeypatch, **env)
    result = _run(Free(config), config)
    assert result.status == "ok", result.narrative
    assert result.narrative["costUsd"] == "0.000000"
    guard = SpendGuard(config, clock=lambda: NOW)
    assert (guard.spent_this_month(), guard.requests_this_month()) == (0, 1)


def test_free_tier_stops_at_the_request_limit_and_counts_failures(monkeypatch) -> None:
    config = _config(monkeypatch, AI_FREE_TIER="true", AI_MONTHLY_REQUEST_LIMIT="3")  # a 503 is retried once
    assert _run(FakeProvider([ProviderError("model_http_error", "busy", 503)]), config).status == "unavailable"
    assert _run(Free(config), config).status == "ok"
    provider = Free(config)
    blocked = _run(provider, config)
    assert blocked.narrative["reason"]["code"] == "monthly_request_limit"
    assert provider.calls == []


def test_defaults_and_unreadable_limit(monkeypatch) -> None:
    assert _config(monkeypatch, AI_FREE_TIER="true").ai_monthly_request_limit == 1000
    assert _config(monkeypatch).ai_monthly_request_limit is None
    broken = _config(monkeypatch, AI_FREE_TIER="true", AI_MONTHLY_REQUEST_LIMIT="lots")
    assert _run(Free(broken), broken).narrative["reason"]["code"] == "monthly_request_limit"


def test_startup_line_reports_pricing(monkeypatch) -> None:
    line = startup_line(_config(monkeypatch, AI_FREE_TIER="true", AI_API_KEY="very-secret"))
    assert line.startswith("AI notes ON") and "free tier (USD 0)" in line and "1000 model calls" in line
    assert "very-secret" not in line
    blocked = startup_line(_config(monkeypatch))
    assert "pricing: not set" in blocked and "AI_FREE_TIER=true" in blocked
