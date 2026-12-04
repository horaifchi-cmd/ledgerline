"""Provider contracts against mocked HTTP. No test here reaches a vendor."""

from __future__ import annotations

from dataclasses import replace
from io import BytesIO
import json

import anthropic
import httpx2
import pytest

from app.config import load_settings, settings
from app.narration import generate_narrative
from app.narration import provider as provider_module
from app.narration.prompt import serialize_fact_bundle
from app.narration.provider import (
    AnthropicProvider,
    OpenAICompatibleProvider,
    ProviderError,
    provider_from_settings,
)
from app.narration.schema import structured_output_schema
from tests.test_narration import _report, _valid_payload

CONFIG = replace(
    settings,
    ai_provider="anthropic",
    ai_api_key="test-key",
    ai_model="claude-sonnet-5-5",
    ai_effort="low",
    ai_max_output_tokens=4000,
    ai_input_cost_per_million_usd=2.0,
    ai_output_cost_per_million_usd=10.0,
    ai_max_cost_usd=None,
    ai_monthly_budget_usd=None,
)


def _anthropic(handler) -> AnthropicProvider:
    client = anthropic.Anthropic(
        api_key="test-key", max_retries=0, http_client=httpx2.Client(transport=httpx2.MockTransport(handler))
    )
    return AnthropicProvider(CONFIG, client=client)


def _message(text: str, stop_reason: str = "end_turn") -> dict:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-sonnet-5-5",
        "content": [{"type": "text", "text": text}],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 5000, "output_tokens": 1000},
    }


def test_anthropic_request_and_response_contract() -> None:
    seen: dict = {}

    def handler(request):
        seen["path"] = request.url.path
        seen["auth"] = request.headers.get("authorization") or request.headers.get("x-api-key")
        seen["body"] = json.loads(request.content)
        return httpx2.Response(200, json=_message(json.dumps(_valid_payload())))

    result = generate_narrative(_report(), provider=_anthropic(handler), settings=CONFIG)

    assert result.status == "ok", result.narrative
    assert result.narrative["provider"] == "anthropic"
    assert result.narrative["tokens"] == {"input": 5000, "output": 1000, "total": 6000}
    assert result.narrative["costUsd"] == "0.020000"
    body = seen["body"]
    assert seen["path"] == "/v1/messages"
    assert seen["auth"].removeprefix("Bearer ") == "test-key"
    assert "temperature" not in body
    assert body["output_config"]["effort"] == "low"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert body["fallbacks"] == [{"model": "claude-sonnet-5"}]


def test_wire_schema_stays_inside_structured_output_limits() -> None:
    wire = json.dumps(structured_output_schema())
    for keyword in ("minLength", "maxLength", "maxItems", "uniqueItems", "pattern", "$schema"):
        assert f'"{keyword}"' not in wire
    assert structured_output_schema()["properties"]["paragraphs"]["minItems"] == 1


def test_relaxed_wire_schema_does_not_relax_validation() -> None:
    payload = _valid_payload()
    payload["paragraphs"] = payload["paragraphs"][:1]
    provider = _anthropic(lambda request: httpx2.Response(200, json=_message(json.dumps(payload))))
    result = generate_narrative(_report(), provider=provider, settings=CONFIG)
    assert result.status == "unavailable"
    assert any(issue["code"] == "schema_invalid" for issue in result.narrative["validation"]["issues"])


@pytest.mark.parametrize(
    ("status", "code"), [(429, "model_rate_limited"), (400, "model_http_error"), (500, "model_http_error")]
)
def test_anthropic_errors_are_mapped_without_leaking_detail(status: int, code: str) -> None:
    provider = _anthropic(
        lambda request: httpx2.Response(status, json={"type": "error", "error": {"type": "x", "message": "secret"}})
    )
    with pytest.raises(ProviderError) as caught:
        provider.complete(system="s", user="u")
    assert caught.value.code == code
    assert "secret" not in caught.value.message


def test_anthropic_truncation_is_not_accepted() -> None:
    provider = _anthropic(
        lambda request: httpx2.Response(200, json=_message(json.dumps(_valid_payload()), "max_tokens"))
    )
    result = generate_narrative(_report(), provider=provider, settings=CONFIG)
    assert result.status == "unavailable"
    assert any(issue["code"] == "model_truncated" for issue in result.narrative["validation"]["issues"])


def test_openai_compatible_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict = {}

    def fake_urlopen(request, timeout):
        seen["url"] = request.full_url
        seen["body"] = json.loads(request.data)
        return BytesIO(
            json.dumps(
                {
                    "model": "m",
                    "choices": [{"message": {"content": json.dumps(_valid_payload())}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5},
                }
            ).encode()
        )

    monkeypatch.setattr(provider_module, "urlopen", fake_urlopen)
    config = replace(CONFIG, ai_provider="openai-compatible", ai_model="m", ai_base_url="https://example.test/v1")
    result = generate_narrative(_report(), provider=OpenAICompatibleProvider(config), settings=config)
    assert result.status == "ok", result.narrative
    assert seen["url"] == "https://example.test/v1/chat/completions"
    assert seen["body"]["response_format"]["json_schema"]["strict"] is True


def test_provider_selection(monkeypatch: pytest.MonkeyPatch) -> None:
    assert isinstance(provider_from_settings(CONFIG), AnthropicProvider)
    assert provider_from_settings(replace(CONFIG, ai_api_key="")) is None
    monkeypatch.setenv("AI_PROVIDER", "anthropic")
    monkeypatch.setenv("AI_MONTHLY_BUDGET_USD", "thirty")
    loaded = load_settings()
    assert loaded.ai_provider == "anthropic"
    assert loaded.ai_monthly_budget_usd == 0.0


def test_prompt_copy_renames_banned_field_names_without_touching_the_report() -> None:
    report = _report()
    sent = serialize_fact_bundle(report)
    assert "macdSignal" not in sent and "macdAverageLine" in sent
    assert "histogram" not in sent.lower() and "above its average line" not in sent
    assert "MACD is below its average line" in sent
    assert report["facts"]["momentum"]["macdSignal"] == 6.0365
