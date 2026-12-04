"""Outbound sign-in email behind one small interface."""

from __future__ import annotations

from email.message import EmailMessage
import json
import smtplib
import ssl
from typing import Protocol
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from ..config import Settings

RESEND_URL = "https://api.resend.com/emails"


class EmailError(Exception):
    pass


class EmailSender(Protocol):
    def send_sign_in_link(self, *, to: str, link: str, code: str, minutes: int) -> None: ...


def _subject(code: str) -> str:
    return f"{code} is your Ledgerline sign-in code"


def _body(link: str, code: str, minutes: int) -> str:
    return (
        f"Your Ledgerline sign-in code is: {code}\n\n"
        f"Type it on the sign-in page, or open this link:\n{link}\n\n"
        f"Both work once and expire in {minutes} minutes. "
        "If you didn't ask for this, you can ignore the email."
    )


class ConsoleSender:
    """Development only: prints the link to the API console."""

    def send_sign_in_link(self, *, to: str, link: str, code: str, minutes: int) -> None:
        print(f"[ledgerline] sign-in link for {to} (expires in {minutes} min): {link}", flush=True)
        print(f"[ledgerline] sign-in code for {to}: {code}", flush=True)


class ResendSender:
    def __init__(self, api_key: str, sender: str) -> None:
        self._api_key = api_key
        self._sender = sender

    def send_sign_in_link(self, *, to: str, link: str, code: str, minutes: int) -> None:
        body = {
            "from": self._sender,
            "to": [to],
            "subject": _subject(code),
            "text": _body(link, code, minutes),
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

    def send_sign_in_link(self, *, to: str, link: str, code: str, minutes: int) -> None:
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = to
        message["Subject"] = _subject(code)
        message.set_content(_body(link, code, minutes))
        try:
            with smtplib.SMTP_SSL(self._host, self._port, timeout=15, context=ssl.create_default_context()) as server:
                server.login(self._username, self._password)
                server.send_message(message)
        except smtplib.SMTPAuthenticationError:
            raise EmailError("the mail server refused the username or password") from None
        except (smtplib.SMTPException, OSError):
            raise EmailError("the mail server did not accept the message") from None


def sender_from_settings(settings: Settings) -> EmailSender:
    if settings.email_provider == "resend":
        if not settings.resend_api_key or not settings.email_from:
            raise EmailError("RESEND_API_KEY and EMAIL_FROM are required")
        return ResendSender(settings.resend_api_key, settings.email_from)
    if settings.email_provider == "smtp":
        if not settings.smtp_username or not settings.smtp_password:
            raise EmailError("SMTP_USERNAME and SMTP_PASSWORD are required")
        return SmtpSender(
            settings.smtp_host,
            settings.smtp_port,
            settings.smtp_username,
            settings.smtp_password,
            settings.email_from or settings.smtp_username,
        )
    if settings.email_provider == "console":
        # Printing live sign-in links into a deployed server's logs would hand
        # accounts to anyone who can read them.
        if urlsplit(settings.app_url).hostname not in {"127.0.0.1", "localhost"}:
            raise EmailError("EMAIL_PROVIDER=console is only allowed on a local APP_URL")
        return ConsoleSender()
    raise EmailError("unknown EMAIL_PROVIDER")
