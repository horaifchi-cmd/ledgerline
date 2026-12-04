"""Runtime configuration, read once at process start.

The API is not started without an explicit database URL and session secret in
deployed environments. Local defaults exist so the checked-in demo can run.

The model provider is optional. With no AI_MODEL and AI_API_KEY the API returns
the deterministic report with narrative_status=unavailable; it never guesses at
a model result.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlsplit

def load_env_file() -> None:
    """Load ENV_FILE when the operator names one. Existing variables win.

    Opt-in on purpose: tests and CI never pick up a developer's real keys just
    because a .env file happens to sit in the working directory.
    """

    path = os.environ.get("ENV_FILE", "").strip()
    if not path or not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            if value:
                os.environ.setdefault(key.strip(), value)


def _database_url() -> str:
    url = os.environ.get("DATABASE_URL", "").strip() or "postgresql+psycopg://postgres@127.0.0.1:55432/ledgerline"
    # Hosts hand out plain postgresql:// addresses; the app uses psycopg.
    if url.startswith(("postgres://", "postgresql://")):
        url = "postgresql+psycopg://" + url.split("://", 1)[1]
    return url


def _budget(name: str) -> Optional[float]:
    """Unset means no budget. A set but unreadable budget blocks all spend."""

    raw = os.environ.get(name, "").strip()
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError:
        return 0.0
    return value if 0 <= value < float("inf") else 0.0


def _rate(name: str) -> Optional[float]:
    """A per-token price. 0 is a real price (free); empty or unreadable is unknown."""

    raw = os.environ.get(name, "").strip()
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if 0 <= value < float("inf") else None


def _request_limit(free_tier: bool) -> Optional[int]:
    """Model calls allowed per month. Set but unreadable blocks all calls."""

    raw = os.environ.get("AI_MONTHLY_REQUEST_LIMIT", "").strip()
    if not raw:
        return FREE_TIER_DEFAULT_REQUESTS if free_tier else None
    return int(raw) if raw.isascii() and raw.isdigit() else 0


def _optional_float(name: str) -> Optional[float]:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if value > 0 else None

AI_PROVIDERS = frozenset({"anthropic", "openai-compatible"})
AI_EFFORTS = frozenset({"low", "medium", "high"})
# Our own ceiling, not any provider's published quota.
FREE_TIER_DEFAULT_REQUESTS = 1000


@dataclass(frozen=True)
class Settings:
    database_url: str
    session_secret: str
    web_origins: tuple[str, ...]
    ai_provider: str
    ai_api_key: str
    ai_base_url: str
    ai_model: str
    ai_timeout_seconds: float
    ai_max_output_tokens: int
    ai_input_cost_per_million_usd: Optional[float]
    ai_output_cost_per_million_usd: Optional[float]
    ai_max_cost_usd: Optional[float]
    ai_monthly_budget_usd: Optional[float]
    ai_effort: str
    ai_free_tier: bool
    ai_monthly_request_limit: Optional[int]
    app_url: str
    google_client_id: str
    google_client_secret: str
    oauth_redirect_url: str
    email_provider: str
    email_from: str
    resend_api_key: str
    smtp_host: str
    smtp_port: int
    smtp_username: str
    smtp_password: str
    code_ttl_minutes: int
    demo_mode: bool

    @property
    def is_local(self) -> bool:
        return urlsplit(self.app_url).hostname in {"127.0.0.1", "localhost"}

    @property
    def demo_enabled(self) -> bool:
        """DEMO_MODE counts only on a local address, never on a deployed one."""

        return self.demo_mode and self.is_local

    @property
    def google_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def ai_configured(self) -> bool:
        return self.ai_provider in AI_PROVIDERS and bool(self.ai_api_key) and bool(self.ai_model)

def load_settings() -> Settings:
    origins = tuple(
        origin.strip()
        for origin in os.environ.get(
            "WEB_ORIGINS", "http://127.0.0.1:3000,http://localhost:3000"
        ).split(",")
        if origin.strip()
    )
    provider = os.environ.get("AI_PROVIDER", "none").strip().lower() or "none"
    if provider != "none" and provider not in AI_PROVIDERS:
        provider = "none"
    try:
        timeout = float(os.environ.get("AI_TIMEOUT_SECONDS", "20"))
    except ValueError:
        timeout = 20.0
    if timeout <= 0 or timeout > 120:
        timeout = 20.0
    try:
        max_tokens = int(os.environ.get("AI_MAX_OUTPUT_TOKENS", "1800"))
    except ValueError:
        max_tokens = 1800
    if max_tokens < 256 or max_tokens > 8192:
        max_tokens = 1800
    effort = os.environ.get("AI_EFFORT", "low").strip().lower()
    if effort not in AI_EFFORTS:
        effort = ""
    app_url = (os.environ.get("APP_URL", "").strip() or "http://127.0.0.1:3000").rstrip("/")
    try:
        code_ttl = int(os.environ.get("SIGN_IN_CODE_TTL_MINUTES", "15"))
    except ValueError:
        code_ttl = 15
    if code_ttl < 1 or code_ttl > 60:
        code_ttl = 15
    try:
        smtp_port = int(os.environ.get("SMTP_PORT", "465"))
    except ValueError:
        smtp_port = 465
    free_tier = os.environ.get("AI_FREE_TIER", "").strip().lower() == "true"
    return Settings(
        smtp_host=os.environ.get("SMTP_HOST", "").strip() or "smtp.gmail.com",
        smtp_port=smtp_port,
        smtp_username=os.environ.get("SMTP_USERNAME", "").strip(),
        # Google shows app passwords in groups; the spaces are not part of them.
        smtp_password=os.environ.get("SMTP_PASSWORD", "").replace(" ", ""),
        app_url=app_url,
        google_client_id=os.environ.get("GOOGLE_CLIENT_ID", "").strip(),
        google_client_secret=os.environ.get("GOOGLE_CLIENT_SECRET", "").strip(),
        oauth_redirect_url=os.environ.get("OAUTH_REDIRECT_URL", "").strip() or f"{app_url}/v1/auth/google/callback",
        email_provider=os.environ.get("EMAIL_PROVIDER", "").strip().lower() or "console",
        email_from=os.environ.get("EMAIL_FROM", "").strip(),
        resend_api_key=os.environ.get("RESEND_API_KEY", "").strip(),
        code_ttl_minutes=code_ttl,
        demo_mode=os.environ.get("DEMO_MODE", "").strip().lower() == "true",
        database_url=_database_url(),
        session_secret=os.environ.get("SESSION_SECRET", ""),
        web_origins=origins,
        ai_provider=provider,
        ai_api_key=os.environ.get("AI_API_KEY", "").strip(),
        ai_base_url=os.environ.get("AI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
        ai_model=os.environ.get("AI_MODEL", "").strip(),
        ai_timeout_seconds=timeout,
        ai_max_output_tokens=max_tokens,
        ai_input_cost_per_million_usd=0.0 if free_tier else _rate("AI_INPUT_COST_PER_MILLION_USD"),
        ai_output_cost_per_million_usd=0.0 if free_tier else _rate("AI_OUTPUT_COST_PER_MILLION_USD"),
        ai_free_tier=free_tier,
        ai_monthly_request_limit=_request_limit(free_tier),
        ai_max_cost_usd=_optional_float("AI_MAX_COST_USD"),
        ai_monthly_budget_usd=_budget("AI_MONTHLY_BUDGET_USD"),
        ai_effort=effort,
    )


load_env_file()
settings = load_settings()
