"""Redirect targets, client addresses, and log hygiene."""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
from urllib.parse import urlsplit

from fastapi import Request

from ..config import settings

CLIENT_IP_HEADER = "x-ledgerline-client-ip"
CLIENT_IP_PROOF_HEADER = "x-ledgerline-client-proof"
_SECRET_PARAMS = re.compile(r"([?&](?:token|code|state)=)[^&\s\"]+")


def safe_next(value: str | None) -> str:
    """Return an internal path, or "/" for anything that could leave the site."""

    if not value or len(value) > 512 or not value.startswith("/") or value.startswith("//"):
        return "/"
    if "\\" in value or any(ord(char) <= 32 or ord(char) == 127 for char in value):
        return "/"
    parts = urlsplit(value)
    if parts.scheme or parts.netloc:
        return "/"
    first = parts.path.split("/")[1] if "/" in parts.path else ""
    if first in {"sign-in", "sign-up", "v1", "api"}:
        return "/"
    return value


def client_ip_proof(ip: str, secret: str) -> str:
    return hmac.new(secret.encode(), f"client-ip:{ip}".encode(), hashlib.sha256).hexdigest()


def client_ip(request: Request) -> str:
    """Trust a forwarded address only when the web server vouches for it."""

    ip = request.headers.get(CLIENT_IP_HEADER, "").strip()
    proof = request.headers.get(CLIENT_IP_PROOF_HEADER, "")
    if ip and len(ip) <= 64 and settings.session_secret:
        if hmac.compare_digest(proof.encode(), client_ip_proof(ip, settings.session_secret).encode()):
            return ip
    return request.client.host if request.client else "unknown"


class RedactSecrets(logging.Filter):
    """Keep sign-in tokens and OAuth codes out of the access log."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                _SECRET_PARAMS.sub(r"\1[redacted]", arg) if isinstance(arg, str) else arg
                for arg in record.args
            )
        return True
