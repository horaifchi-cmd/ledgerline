"""Narrative orchestration: prompt, one repair, validation, and safe fallback.

The deterministic report is never withheld because a model failed. On any
provider or validation failure the result carries narrative_status=unavailable
and the cause, while the stored deterministic sections remain complete.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import json
import logging
from time import monotonic
from typing import Any

from ..config import Settings, settings as default_settings
from .budget import SpendGuard
from .prompt import build_prompts, build_repair_prompt
from .provider import NarrativeProvider, ProviderError, ProviderResult, provider_from_settings
from .schema import NARRATIVE_PROMPT_VERSION, NARRATIVE_SCHEMA_VERSION
from .style import rounded_narrative
from .validate import ValidationIssue, ValidationResult, validate_narrative

logger = logging.getLogger("ledgerline.narration")

# Readers see one calm sentence; the reason code keeps the cause for operators.
UNAVAILABLE_MESSAGE = (
    "The written summary isn't available for this report. Every finding below is complete and cited."
)


@dataclass(frozen=True)
class NarrationResult:
    narrative: dict[str, Any]

    @property
    def status(self) -> str:
        return str(self.narrative.get("status", "unavailable"))

    @property
    def model(self) -> str | None:
        model = self.narrative.get("model")
        return str(model) if model else None

    @property
    def prompt_version(self) -> str:
        return str(self.narrative.get("promptVersion") or NARRATIVE_PROMPT_VERSION)

def generate_narrative(
    report: dict[str, Any],
    *,
    provider: NarrativeProvider | None = None,
    settings: Settings | None = None,
    guard: SpendGuard | None = None,
) -> NarrationResult:
    config = settings or default_settings
    if provider is None:
        provider = provider_from_settings(config)

    model_name = getattr(provider, "model", None) or (config.ai_model or None)
    if provider is None:
        return NarrationResult(_unavailable("provider_not_configured", model_name, 0, 0, None, None, skipped=True))
    if guard is None:
        guard = SpendGuard(config)
    blocked = guard.blocked()
    if blocked:
        return NarrationResult(_unavailable(blocked, model_name, 0, 0, None, None, skipped=True, provider=provider.name))

    system, user = build_prompts(report)
    started = monotonic()
    attempts = 0
    latency_ms = 0
    input_tokens: int | None = None
    output_tokens: int | None = None
    costs: list[Decimal] = []
    last_issues: list[ValidationIssue] = []
    recorded = True

    for attempt_index in range(2):
        # The first attempt was cleared above; a repair is a second billed call.
        if attempt_index and (not recorded or guard.blocked()):
            break
        attempts += 1
        prompt = user if attempt_index == 0 else build_repair_prompt(user, [issue.code for issue in last_issues])
        attempt_started = monotonic()
        try:
            completion = provider.complete(system=system, user=prompt)
        except ProviderError as error:
            latency_ms += int((monotonic() - attempt_started) * 1000)
            code = "provider_timeout" if error.code == "model_timeout" else "provider_error"
            guard.record_failure(provider.name, str(model_name))
            logger.warning(
                "narration call failed on attempt %s: %s%s (provider %s, model %s)",
                attempts, error.code, f" HTTP {error.status}" if error.status else "", provider.name, model_name,
            )
            return NarrationResult(
                _unavailable(code, model_name, attempts, latency_ms, _token_summary(input_tokens, output_tokens), _cost_summary(costs), skipped=False, provider=provider.name)
            )
        except Exception as error:
            latency_ms += int((monotonic() - attempt_started) * 1000)
            logger.error("narration call failed unexpectedly: %s", type(error).__name__)
            guard.record_failure(provider.name, str(model_name))
            return NarrationResult(
                _unavailable("provider_error", model_name, attempts, latency_ms, _token_summary(input_tokens, output_tokens), _cost_summary(costs), skipped=False, provider=provider.name)
            )

        recorded = guard.record(provider.name, completion)
        latency_ms += completion.latency_ms
        input_tokens = _add(input_tokens, completion.input_tokens)
        output_tokens = _add(output_tokens, completion.output_tokens)
        cost = _decimal(completion.cost_usd)
        if cost is not None:
            costs.append(cost)
        if config.ai_max_cost_usd is not None and costs:
            total = sum(costs, Decimal(0))
            if total > Decimal(str(config.ai_max_cost_usd)):
                return NarrationResult(
                    _unavailable("cost_ceiling", completion.model or model_name, attempts, latency_ms, _token_summary(input_tokens, output_tokens), _cost_summary(costs), skipped=False, provider=provider.name)
                )

        payload, parse_issues = _parse(completion)
        if parse_issues:
            last_issues = parse_issues
        else:
            result = validate_narrative(payload, report)
            if result.ok:
                headline, paragraphs = rounded_narrative(payload)
                return NarrationResult(
                    {
                        "status": "ok",
                        "schemaVersion": NARRATIVE_SCHEMA_VERSION,
                        "headline": headline,
                        "paragraphs": paragraphs,
                        "provider": provider.name,
                        "model": completion.model or model_name,
                        "promptVersion": NARRATIVE_PROMPT_VERSION,
                        "temperature": 0.1,
                        "attempts": attempts,
                        "latencyMs": latency_ms,
                        "tokens": _token_summary(input_tokens, output_tokens),
                        "costUsd": _cost_summary(costs),
                        "validation": result.to_dict(),
                    }
                )
            last_issues = result.issues

        if attempt_index == 1:
            break

    logger.warning(
        "narration rejected after %s attempt(s): %s (model %s)",
        attempts, ", ".join(sorted({issue.code for issue in last_issues})) or "unknown", model_name,
    )
    total_latency = latency_ms or int((monotonic() - started) * 1000)
    return NarrationResult(
        _unavailable(
            "validation_failed",
            model_name,
            attempts,
            total_latency,
            _token_summary(input_tokens, output_tokens),
            _cost_summary(costs),
            issues=last_issues,
            skipped=False,
            provider=provider.name,
        )
    )

def _parse(result: ProviderResult) -> tuple[Any, list[ValidationIssue]]:
    try:
        payload = json.loads(result.text)
    except (json.JSONDecodeError, TypeError):
        return None, [ValidationIssue("invalid_json", "$", "The model did not return a JSON object.")]
    if not isinstance(payload, dict):
        return None, [ValidationIssue("schema_invalid", "$", "The model returned a non-object value.")]
    if result.finish_reason == "length":
        return payload, [ValidationIssue("model_truncated", "$", "The model response was truncated.")]
    return payload, []

def _unavailable(
    code: str,
    model_name: str | None,
    attempts: int,
    latency_ms: int,
    tokens: dict[str, int | None] | None,
    cost_usd: str | None,
    *,
    issues: list[ValidationIssue] | None = None,
    skipped: bool,
    provider: str = "none",
) -> dict[str, Any]:
    return {
        "status": "unavailable",
        "schemaVersion": NARRATIVE_SCHEMA_VERSION,
        "promptVersion": NARRATIVE_PROMPT_VERSION,
        "provider": provider,
        "model": model_name,
        "temperature": 0.1,
        "attempts": attempts,
        "latencyMs": latency_ms,
        "tokens": tokens or {"input": None, "output": None, "total": None},
        "costUsd": cost_usd,
        "reason": {"code": code, "message": UNAVAILABLE_MESSAGE},
        "validation": {
            "status": "skipped" if skipped else "failed",
            "issues": [issue.to_dict() for issue in issues or []],
        },
    }

def _add(current: int | None, value: int | None) -> int | None:
    if value is None:
        return current
    return (current or 0) + value

def _token_summary(input_tokens: int | None, output_tokens: int | None) -> dict[str, int | None]:
    total = None if input_tokens is None and output_tokens is None else (input_tokens or 0) + (output_tokens or 0)
    return {"input": input_tokens, "output": output_tokens, "total": total}

def _decimal(value: str | None) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(value)
    except (InvalidOperation, ValueError):
        return None

def _cost_summary(costs: list[Decimal]) -> str | None:
    if not costs:
        return None
    return str(sum(costs, Decimal(0)).quantize(Decimal("0.000001")))

__all__ = ["NarrationResult", "generate_narrative"]
