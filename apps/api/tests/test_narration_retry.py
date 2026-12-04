"""One retry after a transient failure, inside the same limits."""

from __future__ import annotations

from dataclasses import replace
import json

import pytest

from app.config import settings
from app.narration import generate_narrative
from app.narration import service
from app.narration.provider import ProviderError
from tests.test_narration import FakeProvider, _report, _valid_payload

GOOD = json.dumps(_valid_payload())


class Guard:
    def __init__(self, allow: int = 99) -> None:
        self.allow, self.calls = allow, 0

    def blocked(self):
        return "monthly_request_limit" if self.calls >= self.allow else None

    def record(self, *args) -> bool:
        self.calls += 1
        return True

    def record_failure(self, *args) -> None:
        self.calls += 1


def _run(responses, **kwargs):
    provider = FakeProvider(responses)
    return generate_narrative(_report(), provider=provider, guard=kwargs.pop("guard", Guard()), **kwargs), provider


@pytest.mark.parametrize(
    "error",
    [
        ProviderError("model_http_error", "busy", 503),
        ProviderError("model_rate_limited", "slow down", 429),
        ProviderError("model_timeout", "late"),
    ],
)
def test_transient_failures_are_retried_once_after_a_short_wait(error, retry_pauses) -> None:
    result, provider = _run([error, GOOD])
    assert result.status == "ok", result.narrative
    assert (len(provider.calls), result.narrative["attempts"]) == (2, 2)
    assert len(retry_pauses) == 1 and 2.0 <= retry_pauses[0] <= 4.0


def test_only_one_retry(retry_pauses) -> None:
    result, provider = _run([ProviderError("model_http_error", "busy", 503)])
    assert result.status == "unavailable" and len(provider.calls) == 2 and len(retry_pauses) == 1


@pytest.mark.parametrize("status", [400, 401, 500])
def test_other_errors_are_not_retried(status, retry_pauses) -> None:
    _, provider = _run([ProviderError("model_http_error", "no", status), GOOD])
    assert len(provider.calls) == 1 and retry_pauses == []


def test_the_monthly_guard_can_refuse_the_retry(retry_pauses) -> None:
    _, provider = _run([ProviderError("model_http_error", "busy", 503), GOOD], guard=Guard(allow=1))
    assert len(provider.calls) == 1 and retry_pauses == []


def test_no_retry_that_could_outlast_the_web_request(retry_pauses) -> None:
    slow = replace(settings, ai_timeout_seconds=service.DEADLINE_SECONDS)
    _, provider = _run([ProviderError("model_timeout", "late"), GOOD], settings=slow)
    assert len(provider.calls) == 1


def test_the_cost_cap_still_applies_after_a_retry() -> None:
    capped = replace(settings, ai_max_cost_usd=0.0001)
    result, provider = _run([ProviderError("model_http_error", "busy", 503), GOOD], settings=capped)
    assert result.narrative["reason"]["code"] == "cost_ceiling" and len(provider.calls) == 2
