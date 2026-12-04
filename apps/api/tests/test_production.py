"""Deployed settings: safe or no start; no demo user in a deployed database."""

from __future__ import annotations

from dataclasses import replace

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import main as main_module
from app.config import load_settings, settings
from app.production import problems
from app.routers import auth as auth_router
from app.tools.deploy_db import MIGRATIONS, _dsn, apply_migrations

LIVE = replace(
    settings,
    app_url="https://web.example",
    web_origins=("https://web.example",),
    session_secret="x" * 44,
    demo_mode=True,
)


def test_safe_production_settings_pass() -> None:
    assert problems(LIVE, {}) == []
    assert not LIVE.demo_enabled, "DEMO_MODE is ignored on a public address"


@pytest.mark.parametrize(
    "change",
    [
        {"session_secret": "short"},
        {"app_url": "http://web.example"},
        {"web_origins": ("http://localhost:3000",)},
        {"web_origins": ("https://other.example",)},
    ],
)
def test_unsafe_production_settings_are_reported(change) -> None:
    assert problems(replace(LIVE, **change), {})


def test_a_hosted_server_without_a_public_address_will_not_start(monkeypatch) -> None:
    monkeypatch.setenv("RENDER", "true")
    with pytest.raises(RuntimeError, match="APP_URL"):
        main_module.create_app()


def test_api_documentation_is_hidden_when_deployed(monkeypatch) -> None:
    monkeypatch.setattr(main_module, "settings", LIVE)
    client = TestClient(main_module.create_app())
    for path in ("/docs", "/openapi.json", "/redoc"):
        assert client.get(path).status_code == 404, path
    assert client.get("/v1/live").json() == {"status": "ok"}


def test_session_cookie_is_secure_http_only_and_same_site_when_deployed(monkeypatch) -> None:
    from fastapi.responses import JSONResponse

    class User:
        id, email = "00000000-0000-4000-8000-0000000000aa", "a@b.co"

    monkeypatch.setattr(auth_router, "settings", LIVE)
    response = JSONResponse({})
    auth_router._set_session(response, User(), "free")
    cookie = response.headers["set-cookie"].lower()
    assert "secure" in cookie and "httponly" in cookie and "samesite=lax" in cookie


def test_a_plain_postgres_address_uses_the_installed_driver(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@host/db?sslmode=require")
    assert load_settings().database_url == "postgresql+psycopg://u:p@host/db?sslmode=require"


def test_migrations_apply_once_and_create_no_users() -> None:
    admin = _dsn().rsplit("/", 1)[0] + "/postgres"
    name = "ledgerline_deploy_test"
    with psycopg.connect(admin, autocommit=True) as connection:
        connection.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
        connection.execute(f"CREATE DATABASE {name}")
    try:
        target = _dsn().rsplit("/", 1)[0] + f"/{name}"
        assert apply_migrations(target) == sorted(path.name for path in MIGRATIONS.glob("*.sql"))
        assert apply_migrations(target) == []
        with psycopg.connect(target) as connection:
            assert connection.execute("SELECT count(*) FROM users").fetchone()[0] == 0
    finally:
        with psycopg.connect(admin, autocommit=True) as connection:
            connection.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
