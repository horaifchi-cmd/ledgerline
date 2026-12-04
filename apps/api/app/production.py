"""Refuse to start a deployed API with unsafe settings."""

from __future__ import annotations

import os
from urllib.parse import urlsplit

from .config import Settings


def problems(settings: Settings, env: dict[str, str] | None = None) -> list[str]:
    environment = os.environ if env is None else env
    if settings.is_local:
        # A hosted server left on the local default would allow the demo and
        # print sign-in codes into its logs.
        return ["APP_URL must be the public https address"] if environment.get("RENDER") else []
    found: list[str] = []
    if len(settings.session_secret) < 32:
        found.append("SESSION_SECRET must be at least 32 characters")
    if urlsplit(settings.app_url).scheme != "https":
        found.append("APP_URL must use https")
    if any(urlsplit(origin).scheme != "https" or urlsplit(origin).hostname in {"localhost", "127.0.0.1"} for origin in settings.web_origins):
        found.append("WEB_ORIGINS must list only public https addresses")
    if settings.app_url not in {origin.rstrip("/") for origin in settings.web_origins}:
        found.append("WEB_ORIGINS must include APP_URL")
    return found
