"""Outbound sign-in email behind one small interface."""

from __future__ import annotations

from email.message import EmailMessage
import json
import logging
import smtplib
import ssl
from typing import Protocol
from urllib.error import URLError
from urllib.request import Request, urlopen

from ..config import Settings

RESEND_URL = "https://api.resend.com/emails"
logger = logging.getLogger("ledgerline.auth")


class EmailError(Exception):
    pass


class EmailSender(Protocol):
    def send_sign_in_code(self, *, to: str, code: str, minutes: int) -> None: ...


def _subject(code: str) -> str:
    return f"{code} is your Ledgerline sign-in code"


def _body(code: str, minutes: int) -> str:
    return (
        f"Your Ledgerline sign-in code is: {code}\n\n"
        "Type it on the sign-in page.\n\n"
        f"It works once and expires in {minutes} minutes. "
        "If you didn't ask for it, you can ignore this email."
    )


class ConsoleSender:
    """Development only: prints the code in the API console."""

    def send_sign_in_code(self, *, to: str, code: str, minutes: int) -> None:
        print(f"[ledgerline] sign-in code for {to} (expires in {minutes} min): {code}", flush=True)


class ResendSender:
    def __init__(self, api_key: str, sender: str) -> None:
        self._api_key = api_key
        self._sender = sender

    def send_sign_in_code(self, *, to: str, code: str, minutes: int) -> None:
        body = {
            "from": self._sender,
            "to": [to],
            "subject": _subject(code),
            "text": _body(code, minutes),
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


class SmtpSender:
    """Any SMTP server over TLS, for example Gmail with an app password."""

    def __init__(self, host: str, port: int, username: str, password: str, sender: str) -> None:
        self._host, self._port = host, port
        self._username, self._password = username, password
        self._sender = sender

    def send_sign_in_code(self, *, to: str, code: str, minutes: int) -> None:
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = to
        message["Subject"] = _subject(code)
        message.set_content(_body(code, minutes))
        try:
            with smtplib.SMTP_SSL(self._host, self._port, timeout=15, context=ssl.create_default_context()) as server:
                server.login(self._username, self._password)
                server.send_message(message)
        except smtplib.SMTPAuthenticationError:
            raise EmailError("the mail server refused the username or password") from None
        except (smtplib.SMTPException, OSError):
            raise EmailError("the mail server did not accept the message") from None


def _missing(settings: Settings) -> str | None:
    """Why the chosen real email provider cannot send, or None."""

    if settings.email_provider == "resend" and not (settings.resend_api_key and settings.email_from):
        return "RESEND_API_KEY and EMAIL_FROM are required"
    if settings.email_provider == "smtp" and not (settings.smtp_username and settings.smtp_password):
        return "SMTP_USERNAME and SMTP_PASSWORD are required"
    if settings.email_provider not in {"console", "resend", "smtp"}:
        return "unknown EMAIL_PROVIDER"
    return None


def delivery(settings: Settings) -> str:
    """"console" when codes are printed locally, otherwise "email"."""

    if settings.is_local and (settings.email_provider == "console" or _missing(settings)):
        return "console"
    return "email"


def sender_from_settings(settings: Settings) -> EmailSender:
    missing = _missing(settings)
    if delivery(settings) == "console":
        # A half-configured provider must not lock a developer out.
        if missing:
            logger.warning("email provider not ready (%s); printing the code here instead", missing)
        return ConsoleSender()
    if missing:
        raise EmailError(missing)
    if settings.email_provider == "resend":
        return ResendSender(settings.resend_api_key, settings.email_from)
    if settings.email_provider == "smtp":
        return SmtpSender(
            settings.smtp_host,
            settings.smtp_port,
            settings.smtp_username,
            settings.smtp_password,
            settings.email_from or settings.smtp_username,
        )
    # Printing codes into a deployed server's logs would hand accounts to anyone
    # who can read them.
    raise EmailError("EMAIL_PROVIDER=console is only allowed on a local APP_URL")
