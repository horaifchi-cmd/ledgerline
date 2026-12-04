"""One server-side, OpenAI-compatible structured-output provider.

No provider is selected by default. The key is never sent to the browser and
never included in an error message or report. Cost is recorded only when the
operator supplies per-million-token prices; otherwise it remains unavailable
rather than being invented.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import json
import socket
from time import monotonic
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ..config import Settings
from .schema import completion_schema

class ProviderError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message

@dataclass(frozen=True)
class ProviderResult:
    text: str
    model: str
    input_tokens: int | None
    output_tokens: int | None
    cost_usd: str | None
    latency_ms: int
    finish_reason: str | None

class NarrativeProvider(Protocol):
    name: str
    model: str

    def complete(self, *, system: str, user: str) -> ProviderResult:
        ...

class OpenAICompatibleProvider:
    name = "openai-compatible"

    def __init__(self, settings: Settings) -> None:
        self.model = settings.ai_model
        self._api_key = settings.ai_api_key
        self._base_url = settings.ai_base_url
        self._timeout = settings.ai_timeout_seconds
        self._max_tokens = settings.ai_max_output_tokens
        self._input_rate = settings.ai_input_cost_per_million_usd
        self._output_rate = settings.ai_output_cost_per_million_usd

    def complete(self, *, system: str, user: str) -> ProviderResult:
        started = monotonic()
        payload = {
            "model": self.model,
            "temperature": 0.1,
            "max_tokens": self._max_tokens,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "ledgerline_analysis_narrative",
                    "strict": True,
                    "schema": completion_schema(),
                },
            },
        }
        body = json.dumps(payload, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
        request = Request(
            f"{self._base_url}/chat/completions",
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=self._timeout) as response:
                raw = response.read(2_000_000)
        except HTTPError as error:
            if error.code == 429:
                raise ProviderError("model_rate_limited", "The model provider is rate limiting requests.") from None
            raise ProviderError("model_http_error", "The model provider rejected the request.") from None
        except (TimeoutError, socket.timeout):
            raise ProviderError("model_timeout", "The model provider did not respond in time.") from None
        except URLError as error:
            if isinstance(getattr(error, "reason", None), (TimeoutError, socket.timeout)):
                raise ProviderError("model_timeout", "The model provider did not respond in time.") from None
            raise ProviderError("model_unavailable", "The model provider is unreachable.") from None
        except OSError:
            raise ProviderError("model_unavailable", "The model provider is unreachable.") from None

        latency_ms = int((monotonic() - started) * 1000)
        try:
            decoded = json.loads(raw)
            choice = decoded["choices"][0]
            content = choice["message"]["content"]
            if not isinstance(content, str):
                raise ValueError("content is not text")
            usage = decoded.get("usage") or {}
            input_tokens = _token_count(usage.get("prompt_tokens"))
            output_tokens = _token_count(usage.get("completion_tokens"))
            model = str(decoded.get("model") or self.model)
            finish_reason = choice.get("finish_reason")
        except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError):
            raise ProviderError("model_malformed_response", "The model provider returned an unusable envelope.") from None

        return ProviderResult(
            text=content,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=self._cost(input_tokens, output_tokens),
            latency_ms=latency_ms,
            finish_reason=str(finish_reason) if finish_reason else None,
        )

    def _cost(self, input_tokens: int | None, output_tokens: int | None) -> str | None:
        if self._input_rate is None or self._output_rate is None:
            return None
        if input_tokens is None or output_tokens is None:
            return None
        try:
            amount = (
                Decimal(input_tokens) * Decimal(str(self._input_rate))
                + Decimal(output_tokens) * Decimal(str(self._output_rate))
            ) / Decimal(1_000_000)
        except (InvalidOperation, ValueError):
            return None
        return f"{amount.quantize(Decimal('0.000001'))}"

def _token_count(value: Any) -> int | None:
    return int(value) if isinstance(value, int) and value >= 0 else None

def provider_from_settings(settings: Settings) -> NarrativeProvider | None:
    if settings.ai_configured:
        return OpenAICompatibleProvider(settings)
    return None

def is_loopback(base_url: str) -> bool:
    return base_url.startswith(("http://127.0.0.1", "http://localhost", "https://127.0.0.1", "https://localhost"))
