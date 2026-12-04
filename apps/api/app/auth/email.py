"""Outbound sign-in email behind one small interface."""

from __future__ import annotations

import json
from typing import Protocol
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from ..config import Settings

RESEND_URL = "https://api.resend.com/emails"


class EmailError(Exception):
    pass


class EmailSender(Protocol):
    def send_sign_in_link(self, *, to: str, link: str, minutes: int) -> None: ...


class ConsoleSender:
    """Development only: prints the link to the API console."""

    def send_sign_in_link(self, *, to: str, link: str, minutes: int) -> None:
        print(f"[ledgerline] sign-in link for {to} (expires in {minutes} min): {link}", flush=True)


class ResendSender:
    def __init__(self, api_key: str, sender: str) -> None:
        self._api_key = api_key
        self._sender = sender

    def send_sign_in_link(self, *, to: str, link: str, minutes: int) -> None:
        body = {
            "from": self._sender,
            "to": [to],
            "subject": "Your Ledgerline sign-in link",
            "text": (
                f"Sign in to Ledgerline:\n\n{link}\n\n"
                f"The link works once and expires in {minutes} minutes. "
                "If you didn't ask for it, you can ignore this email."
            ),
        }
        request = Request(
            RESEND_URL,
            data=json.dumps(body).encode(),
            method="POST",
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "User-Agent": "ledgerline-api",
            },
        )
        try:
            with urlopen(request, timeout=10) as response:
                response.read(10_000)
        except (URLError, OSError, TimeoutError):
            raise EmailError("the email provider did not accept the message") from None


def sender_from_settings(settings: Settings) -> EmailSender:
    if settings.email_provider == "resend":
        if not settings.resend_api_key or not settings.email_from:
            raise EmailError("RESEND_API_KEY and EMAIL_FROM are required")
        return ResendSender(settings.resend_api_key, settings.email_from)
    if settings.email_provider == "console":
        # Printing live sign-in links into a deployed server's logs would hand
        # accounts to anyone who can read them.
        if urlsplit(settings.app_url).hostname not in {"127.0.0.1", "localhost"}:
            raise EmailError("EMAIL_PROVIDER=console is only allowed on a local APP_URL")
        return ConsoleSender()
    raise EmailError("unknown EMAIL_PROVIDER")
