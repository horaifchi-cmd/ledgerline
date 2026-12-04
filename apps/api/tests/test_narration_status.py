"""Operators can see why AI notes are or are not running, without secrets."""

from __future__ import annotations

from dataclasses import replace
import logging

from app.config import settings
from app.narration import generate_narrative
from app.narration.provider import ProviderError
from app.narration.status import startup_line
from tests.test_narration import FakeProvider, _report

READY = replace(
    settings,
    ai_provider="openai-compatible",
    ai_api_key="super-secret-key",
    ai_model="some-model",
    ai_base_url="https://models.example.test/v1/openai",
    ai_monthly_budget_usd=30.0,
    ai_input_cost_per_million_usd=0.3,
    ai_output_cost_per_million_usd=2.5,
)


def test_startup_line_names_provider_and_model_only() -> None:
    line = startup_line(READY)
    assert line.startswith("AI notes ON")
    assert "openai-compatible" in line and "some-model" in line and "models.example.test" in line
    assert "super-secret-key" not in line


def test_startup_line_explains_the_reported_block() -> None:
    line = startup_line(replace(READY, ai_input_cost_per_million_usd=None, ai_output_cost_per_million_usd=None))
    assert line.startswith("AI notes BLOCKED")
    assert "AI_INPUT_COST_PER_MILLION_USD and AI_OUTPUT_COST_PER_MILLION_USD missing" in line


def test_startup_line_when_not_configured() -> None:
    assert "missing AI_API_KEY" in startup_line(replace(READY, ai_api_key=""))


def test_provider_failures_are_logged_with_their_status(caplog) -> None:
    provider = FakeProvider([ProviderError("model_http_error", "rejected", 503)])
    with caplog.at_level(logging.WARNING, logger="ledgerline.narration"):
        generate_narrative(_report(), provider=provider)
    assert "model_http_error HTTP 503" in caplog.text


def test_rejections_are_logged_with_their_codes(caplog) -> None:
    with caplog.at_level(logging.WARNING, logger="ledgerline.narration"):
        generate_narrative(_report(), provider=FakeProvider(["not json"]))
    assert "invalid_json" in caplog.text
