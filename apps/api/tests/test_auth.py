"""Sign-in: single-use links, rate limits, Google checks, first-login account."""

from __future__ import annotations

import base64
from dataclasses import replace
from datetime import UTC, datetime, timedelta
import json
import logging
import re
import time
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, text, update

from app.auth import google
from app.auth.email import EmailError, ResendSender, SmtpSender, sender_from_settings
from app.auth import email as email_module
from app.auth.safety import RedactSecrets, client_ip_proof, safe_next
from app.config import settings
from app.db import SessionLocal
from app.models import AuditLog, Entitlement, LoginToken, UsageLedger, User
from app.routers import auth as router
from app.session import SESSION_COOKIE, read_session_token

DOMAIN = "@auth-test.local"
GOOGLE = replace(settings, google_client_id="client-123", google_client_secret="shh")


def _wipe() -> None:
    with SessionLocal() as db:
        db.execute(text("SET LOCAL session_replication_role = replica"))
        ids = list(db.scalars(select(User.id).where(User.email.like("%" + DOMAIN))))
        for model, column in ((UsageLedger, UsageLedger.user_id), (AuditLog, AuditLog.actor_user_id)):
            db.execute(delete(model).where(column.in_(ids)))
        for table in ("entitlements", "profiles"):
            for user_id in ids:
                db.execute(text(f"DELETE FROM {table} WHERE user_id = :id"), {"id": user_id})
        db.execute(delete(User).where(User.id.in_(ids)))
        db.execute(delete(LoginToken))
        db.commit()


@pytest.fixture(autouse=True)
def clean_auth():
    _wipe()
    yield
    _wipe()


@pytest.fixture()
def web() -> TestClient:
    from app.main import app

    return TestClient(app, follow_redirects=False)


def _request(client: TestClient, email: str):
    return client.post("/v1/auth/code/request", json={"email": email})


def _code(capsys: pytest.CaptureFixture) -> str:
    return re.findall(r"sign-in code for \S+ \(expires in \d+ min\): (\d{6})", capsys.readouterr().out)[-1]


def _verify(web: TestClient, email: str, code: str, **extra):
    return web.post("/v1/auth/code", json={"email": email, "code": code, **extra})


def _sign_in(web: TestClient, capsys, email: str, **extra):
    assert _request(web, email).status_code == 200
    return _verify(web, email, _code(capsys), **extra)


def _wrong(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06d}"


def test_first_login_creates_one_free_account(web: TestClient, capsys) -> None:
    for attempt in range(2):
        response = _sign_in(web, capsys, "New.Person" + DOMAIN, next="/history")
        assert response.status_code == 200, response.text
        assert response.json()["next"] == "/history"
    session = read_session_token(web.cookies.get(SESSION_COOKIE))
    assert session and session.plan == "free" and session.email == "new.person" + DOMAIN
    with SessionLocal() as db:
        users = list(db.scalars(select(User).where(User.email == session.email)))
        assert len(users) == 1
        assert users[0].auth_provider == "email" and users[0].email_verified_at and users[0].last_login_at
        entitlement = db.get(Entitlement, users[0].id)
        assert (entitlement.plan, entitlement.credits_per_period, entitlement.max_watchlist) == ("free", 5, 10)
        grants = list(db.scalars(select(UsageLedger).where(UsageLedger.user_id == users[0].id)))
        assert [(row.kind, row.credits_delta) for row in grants] == [("grant", 5)]
    me = web.get("/v1/me").json()
    assert me["user"]["provider"] == "email"
    assert web.get("/v1/usage").json()["creditsRemaining"] == 5
    run = web.post("/v1/analyses", headers={"Idempotency-Key": "first"}, json={"symbol": "AAPL"})
    assert run.status_code == 201, run.text


def test_code_expires_and_is_stored_hashed(web: TestClient, capsys) -> None:
    _request(web, "late" + DOMAIN)
    code = _code(capsys)
    with SessionLocal() as db:
        row = db.scalar(select(LoginToken))
        assert code.encode() not in bytes(row.code_hash)
        assert timedelta(minutes=14) < row.expires_at - row.created_at < timedelta(minutes=16)
        db.execute(update(LoginToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
        db.commit()
    assert _verify(web, "late" + DOMAIN, code).status_code == 400
    with SessionLocal() as db:
        assert db.scalar(select(User).where(User.email == "late" + DOMAIN)) is None


def test_known_and_unknown_addresses_get_the_same_answer(web: TestClient, capsys) -> None:
    _sign_in(web, capsys, "known" + DOMAIN)
    known = _request(web, "known" + DOMAIN)
    unknown = _request(web, "unknown" + DOMAIN)
    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())
    with SessionLocal() as db:
        assert db.scalar(select(User).where(User.email == "unknown" + DOMAIN)) is None


def test_five_codes_per_email_per_hour(web: TestClient) -> None:
    for _ in range(5):
        assert _request(web, "keen" + DOMAIN).status_code == 200
    limited = _request(web, "keen" + DOMAIN)
    assert limited.status_code == 429
    assert limited.json()["detail"]["code"] == "rate_limited"


def test_twenty_codes_per_ip_and_only_a_vouched_address_counts(web: TestClient) -> None:
    def from_ip(index: int, ip: str, proof: str | None = None):
        headers = {"x-ledgerline-client-ip": ip, "x-ledgerline-client-proof": proof or client_ip_proof(ip, settings.session_secret)}
        return web.post("/v1/auth/code/request", headers=headers, json={"email": f"p{index}{DOMAIN}"})

    for index in range(20):
        assert from_ip(index, "203.0.113.7").status_code == 200
    assert from_ip(20, "203.0.113.7").status_code == 429
    assert from_ip(21, "203.0.113.8").status_code == 200
    # Forged headers fall back to the real peer, so rotating them buys nothing.
    for index in range(20):
        assert from_ip(100 + index, f"198.51.100.{index}", "forged").status_code == 200
    assert from_ip(200, "198.51.100.200", "forged").status_code == 429


def test_invalid_email_is_refused(web: TestClient) -> None:
    assert _request(web, "not-an-email").status_code == 422


def test_demo_account_cannot_be_entered_by_email_or_while_demo_is_off(web: TestClient, capsys) -> None:
    from app.session import create_session_token

    web.cookies.set(SESSION_COOKIE, create_session_token("00000000-0000-4000-8000-000000000001", "demo@ledgerline.local", "pro"))
    with SessionLocal() as db:
        db.execute(text("UPDATE users SET auth_provider='demo' WHERE id='00000000-0000-4000-8000-000000000001'"))
        db.commit()
    assert web.get("/v1/me").status_code == 401
    web.cookies.clear()
    assert _sign_in(web, capsys, "demo@ledgerline.local").status_code == 400


def test_sign_out_clears_the_session(web: TestClient, capsys) -> None:
    _sign_in(web, capsys, "bye" + DOMAIN)
    assert web.get("/v1/me").status_code == 200
    assert web.post("/v1/auth/sign-out", headers={"origin": "https://evil.example"}).status_code == 403
    response = web.post("/v1/auth/sign-out", headers={"origin": "http://127.0.0.1:3000"})
    assert response.status_code == 200
    assert f'{SESSION_COOKIE}=""' in response.headers["set-cookie"]
    assert web.get("/v1/me").status_code == 401


# ---- Google, with the token endpoint mocked


@pytest.fixture()
def google_on(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(router, "settings", GOOGLE)
    claims: dict = {}

    def fake_exchange(config, code: str, verifier: str) -> str:
        body = {
            "iss": "https://accounts.google.com",
            "aud": "client-123",
            "exp": time.time() + 600,
            "sub": "sub-1",
            "email": "Gina" + DOMAIN,
            "email_verified": True,
            "name": "Gina",
            **claims,
        }
        return "h." + base64.urlsafe_b64encode(json.dumps(body).encode()).decode().rstrip("=") + ".s"

    monkeypatch.setattr(google, "exchange_code", fake_exchange)
    return claims


def _google(web: TestClient, claims: dict, *, state: str | None = None, next_path: str = "/search"):
    start = web.get("/v1/auth/google/start", params={"next": next_path})
    query = parse_qs(urlsplit(start.headers["location"]).query)
    assert query["code_challenge_method"] == ["S256"] and query["code_challenge"]
    claims.setdefault("nonce", query["nonce"][0])
    response = web.get("/v1/auth/google/callback", params={"code": "abc", "state": state or query["state"][0]})
    claims.pop("nonce", None) if claims.get("nonce") == query["nonce"][0] else None
    return response


def test_google_sign_in_creates_then_reuses_the_account(web: TestClient, google_on) -> None:
    for _ in range(2):
        response = _google(web, google_on)
        assert response.headers["location"] == "http://127.0.0.1:3000/search", response.headers
    with SessionLocal() as db:
        users = list(db.scalars(select(User).where(User.email == "gina" + DOMAIN)))
        assert len(users) == 1 and users[0].google_sub == "sub-1" and users[0].auth_provider == "google"
        assert db.query(UsageLedger).filter(UsageLedger.user_id == users[0].id).count() == 1


def test_google_links_to_an_existing_email_account(web: TestClient, google_on, capsys) -> None:
    _sign_in(web, capsys, "gina" + DOMAIN)
    _google(web, google_on)
    with SessionLocal() as db:
        assert db.query(User).filter(User.email == "gina" + DOMAIN).count() == 1


@pytest.mark.parametrize(
    "override",
    [
        {"aud": "someone-else"},
        {"iss": "https://evil.example"},
        {"exp": 1},
        {"email_verified": False},
        {"nonce": "replayed"},
    ],
)
def test_google_rejects_bad_id_tokens(web: TestClient, google_on, override: dict) -> None:
    google_on.update(override)
    response = _google(web, google_on)
    assert "error=google_failed" in response.headers["location"]
    assert web.get("/v1/me").status_code == 401


def test_google_rejects_bad_state_and_missing_flow(web: TestClient, google_on) -> None:
    assert "error=google_failed" in _google(web, google_on, state="wrong").headers["location"]
    web.cookies.clear()
    bare = web.get("/v1/auth/google/callback", params={"code": "abc", "state": "x"})
    assert "error=google_failed" in bare.headers["location"]


def test_google_cancel_is_reported_calmly(web: TestClient, google_on) -> None:
    start = web.get("/v1/auth/google/start")
    state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
    response = web.get("/v1/auth/google/callback", params={"error": "access_denied", "state": state})
    assert "error=google_cancelled" in response.headers["location"]


def test_google_unconfigured(web: TestClient) -> None:
    assert "error=google_unavailable" in web.get("/v1/auth/google/start").headers["location"]


# ---- safety helpers and senders


@pytest.mark.parametrize(
    "value",
    [None, "", "https://evil.example", "//evil.example", "/\\evil.example", "/%0a\n", "javascript:alert(1)", "/ spaced", "/sign-in?next=/", "/v1/auth/sign-out"],
)
def test_next_rejects_anything_external_or_looping(value) -> None:
    assert safe_next(value) == "/"


def test_next_keeps_internal_paths() -> None:
    assert safe_next("/analysis/AAPL?timeframe=1D") == "/analysis/AAPL?timeframe=1D"


def test_access_log_redacts_secrets() -> None:
    record = logging.LogRecord("uvicorn.access", 20, "", 0, "%s %s", ("GET", "/v1/auth/google/callback?code=abc123&next=/x"), None)
    RedactSecrets().filter(record)
    assert "abc123" not in record.getMessage() and "next=/x" in record.getMessage()


def test_console_sender_is_refused_outside_local() -> None:
    with pytest.raises(EmailError):
        sender_from_settings(replace(settings, email_provider="console", app_url="https://app.example"))


@pytest.mark.parametrize("provider", ["smtp", "resend"])
def test_half_configured_email_prints_the_code_locally_and_fails_when_deployed(
    web: TestClient, capsys, monkeypatch, provider: str
) -> None:
    # The reported bug: EMAIL_PROVIDER=smtp with an empty password failed every request.
    local = replace(settings, email_provider=provider, smtp_password="", resend_api_key="")
    monkeypatch.setattr(router, "settings", local)
    assert web.get("/v1/auth/config").json()["emailDelivery"] == "console"
    assert _sign_in(web, capsys, "fallback" + DOMAIN).status_code == 200
    monkeypatch.setattr(router, "settings", replace(local, app_url="https://app.example"))
    failed = _request(web, "deployed" + DOMAIN)
    assert failed.status_code == 503 and failed.json()["detail"]["code"] == "email_failed"


def test_demo_mode_never_applies_to_a_deployed_address() -> None:
    assert replace(settings, demo_mode=True, app_url="http://127.0.0.1:3000").demo_enabled
    assert not replace(settings, demo_mode=True, app_url="https://app.example").demo_enabled
    assert not replace(settings, demo_mode=False).demo_enabled


def test_config_reports_what_the_page_may_offer(web: TestClient, monkeypatch) -> None:
    assert web.get("/v1/auth/config").json() == {"google": False, "demo": False, "emailDelivery": "console"}
    monkeypatch.setattr(router, "settings", GOOGLE)
    assert web.get("/v1/auth/config").json()["google"] is True


def test_resend_request(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict = {}

    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, size):
            return b"{}"

    def fake(request, timeout):
        seen.update(url=request.full_url, body=json.loads(request.data), auth=request.headers["Authorization"])
        return Reply()

    monkeypatch.setattr(email_module, "urlopen", fake)
    ResendSender("re_key", "Ledgerline <hi@example.com>").send_sign_in_code(to="a@b.co", code="012345", minutes=15)
    assert seen["url"] == "https://api.resend.com/emails" and seen["auth"] == "Bearer re_key"
    assert seen["body"]["to"] == ["a@b.co"] and "012345" in seen["body"]["text"]
    assert "http" not in seen["body"]["text"]


def test_asking_for_a_code_does_not_sign_anyone_in(web: TestClient, capsys) -> None:
    response = _request(web, "waiting" + DOMAIN)
    assert SESSION_COOKIE not in response.headers.get("set-cookie", "")
    assert web.get("/v1/me").status_code == 401
    assert _code(capsys) not in response.text


def test_code_signs_in_once(web: TestClient, capsys) -> None:
    _request(web, "coder" + DOMAIN)
    code = _code(capsys)
    ok = _verify(web, "Coder" + DOMAIN, f"{code[:3]} {code[3:]}", next="//evil.example")
    assert ok.status_code == 200 and ok.json()["next"] == "/", ok.text
    assert web.get("/v1/me").status_code == 200
    web.cookies.clear()
    assert _verify(web, "coder" + DOMAIN, code).status_code == 400


def test_five_wrong_guesses_burn_the_code(web: TestClient, capsys) -> None:
    _request(web, "guess" + DOMAIN)
    code = _code(capsys)
    for _ in range(5):
        assert _verify(web, "guess" + DOMAIN, _wrong(code)).status_code == 400
    assert _verify(web, "guess" + DOMAIN, code).status_code == 400
    assert web.get("/v1/me").status_code == 401


def test_only_the_newest_code_for_that_address_works(web: TestClient, capsys) -> None:
    _request(web, "twice" + DOMAIN)
    old = _code(capsys)
    _request(web, "twice" + DOMAIN)
    new = _code(capsys)
    assert _verify(web, "other" + DOMAIN, new).status_code == 400
    if old != new:
        assert _verify(web, "twice" + DOMAIN, old).status_code == 400
    assert _verify(web, "twice" + DOMAIN, new).status_code == 200


def test_smtp_sends_the_code(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict = {}

    class Server:
        def __init__(self, host, port, **kwargs):
            seen["server"] = (host, port)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def login(self, user, password):
            seen["login"] = (user, password)

        def send_message(self, message):
            seen["message"] = message

    monkeypatch.setattr(email_module.smtplib, "SMTP_SSL", Server)
    config = replace(settings, email_provider="smtp", smtp_username="me@gmail.com", smtp_password="abcd", email_from="")
    sender = sender_from_settings(config)
    assert isinstance(sender, SmtpSender)
    sender.send_sign_in_code(to="you@gmail.com", code="012345", minutes=15)
    assert seen["server"] == ("smtp.gmail.com", 465) and seen["login"] == ("me@gmail.com", "abcd")
    assert seen["message"]["To"] == "you@gmail.com" and "012345" in seen["message"].get_content()
    with pytest.raises(EmailError):
        sender_from_settings(replace(config, smtp_password="", app_url="https://app.example"))
