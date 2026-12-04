"""One line, no secrets, saying whether AI notes can run and with what."""

from __future__ import annotations

from urllib.parse import urlsplit

from ..config import Settings


def startup_line(settings: Settings) -> str:
    if not settings.ai_configured:
        missing = [
            name
            for name, value in (
                ("AI_PROVIDER", settings.ai_provider != "none"),
                ("AI_MODEL", settings.ai_model),
                ("AI_API_KEY", settings.ai_api_key),
            )
            if not value
        ]
        return f"AI notes OFF: not configured (missing {', '.join(missing)})"
    host = "api.anthropic.com"
    if settings.ai_provider == "openai-compatible":
        host = urlsplit(settings.ai_base_url).hostname or "unknown host"
    active = f"provider {settings.ai_provider}, model {settings.ai_model}, host {host}"
    budget = settings.ai_monthly_budget_usd
    limit = settings.ai_monthly_request_limit
    unpriced = [
        name
        for name, value in (
            ("AI_INPUT_COST_PER_MILLION_USD", settings.ai_input_cost_per_million_usd),
            ("AI_OUTPUT_COST_PER_MILLION_USD", settings.ai_output_cost_per_million_usd),
        )
        if value is None
    ]
    free = settings.ai_input_cost_per_million_usd == 0 and settings.ai_output_cost_per_million_usd == 0
    if settings.ai_free_tier:
        pricing = "pricing: free tier (USD 0)"
    elif unpriced:
        pricing = "pricing: not set"
    elif free:
        pricing = "pricing: set to USD 0"
    else:
        pricing = "pricing: set"
    limits = [
        "no monthly budget" if budget is None else f"monthly budget USD {budget:g}",
        "no request limit" if limit is None else f"up to {limit} model calls a month",
    ]
    detail = f"{active}; {pricing}; {', '.join(limits)}"
    if budget is not None and unpriced:
        return (
            f"AI notes BLOCKED: {detail}; a monthly budget is set but {' and '.join(unpriced)} missing "
            "(or set AI_FREE_TIER=true for a free provider)"
        )
    if limit == 0:
        return f"AI notes BLOCKED: {detail}; AI_MONTHLY_REQUEST_LIMIT is 0 or unreadable"
    if budget == 0 and not (free and limit is not None):
        return f"AI notes BLOCKED: {detail}; AI_MONTHLY_BUDGET_USD is 0 or unreadable"
    return f"AI notes ON: {detail}"
