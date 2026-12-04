"""Google OpenID Connect, authorization-code flow with PKCE.

The ID token is read from the response of a direct TLS request to Google's token
endpoint, authenticated with the client secret. OpenID Connect Core 3.1.3.7
allows TLS server validation in place of a signature check in exactly that case,
so no JWT library is needed. Never feed this module an ID token that arrived
through the browser.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ..config import Settings

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
ISSUERS = frozenset({"https://accounts.google.com", "accounts.google.com"})
FLOW_COOKIE = "ll_oauth"
FLOW_MAX_AGE_SECONDS = 600


class GoogleError(Exception):
    pass


@dataclass(frozen=True)
class GoogleIdentity:
    sub: str
    email: str
    name: str | None


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(payload: str, secret: str) -> str:
    return _b64(hmac.new(secret.encode(), f"oauth-flow:{payload}".encode(), hashlib.sha256).digest())


def begin(settings: Settings, next_path: str) -> tuple[str, str]:
    """Return (authorization URL, signed flow cookie)."""

    flow = {
        "state": secrets.token_urlsafe(24),
        "verifier": secrets.token_urlsafe(48),
        "nonce": secrets.token_urlsafe(24),
        "next": next_path,
        "iat": int(time.time()),
    }
    payload = _b64(json.dumps(flow).encode())
    query = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": settings.oauth_redirect_url,
            "response_type": "code",
            "scope": "openid email profile",
            "state": flow["state"],
            "nonce": flow["nonce"],
            "code_challenge": _b64(hashlib.sha256(flow["verifier"].encode()).digest()),
            "code_challenge_method": "S256",
            "prompt": "select_account",
        }
    )
    return f"{AUTH_URL}?{query}", f"{payload}.{_sign(payload, settings.session_secret)}"


def read_flow(settings: Settings, cookie: str | None, state: str | None) -> dict:
    if not cookie or not state or cookie.count(".") != 1:
        raise GoogleError("missing state")
    payload, signature = cookie.split(".")
    if not hmac.compare_digest(signature.encode(), _sign(payload, settings.session_secret).encode()):
        raise GoogleError("bad flow signature")
    flow = json.loads(_unb64(payload))
    if not hmac.compare_digest(str(flow["state"]).encode(), state.encode()):
        raise GoogleError("state mismatch")
    if time.time() - flow["iat"] > FLOW_MAX_AGE_SECONDS:
        raise GoogleError("flow expired")
    return flow


def exchange_code(settings: Settings, code: str, verifier: str) -> str:
    body = urlencode(
        {
            "grant_type": "authorization_code",
            "code": code,
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "redirect_uri": settings.oauth_redirect_url,
            "code_verifier": verifier,
        }
    ).encode()
    request = Request(TOKEN_URL, data=body, method="POST", headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urlopen(request, timeout=10) as response:
            return str(json.loads(response.read(100_000))["id_token"])
    except (URLError, OSError, TimeoutError, KeyError, ValueError):
        raise GoogleError("code exchange failed") from None


def verify_id_token(settings: Settings, token: str, nonce: str, now: float | None = None) -> GoogleIdentity:
    try:
        claims = json.loads(_unb64(token.split(".")[1]))
        audience = claims["aud"]
        expires = float(claims["exp"])
        sub = str(claims["sub"])
        email = str(claims["email"]).strip().lower()
    except (IndexError, KeyError, TypeError, ValueError):
        raise GoogleError("unreadable ID token") from None
    if claims.get("iss") not in ISSUERS:
        raise GoogleError("wrong issuer")
    if audience != settings.google_client_id and audience != [settings.google_client_id]:
        raise GoogleError("wrong audience")
    if expires <= (time.time() if now is None else now):
        raise GoogleError("expired")
    if claims.get("nonce") != nonce:
        raise GoogleError("wrong nonce")
    if claims.get("email_verified") not in (True, "true"):
        raise GoogleError("email not verified")
    if not sub or "@" not in email:
        raise GoogleError("missing identity")
    name = claims.get("name")
    return GoogleIdentity(sub=sub, email=email, name=str(name)[:120] if name else None)
