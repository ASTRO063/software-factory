"""Login, sessions, and the guard on every endpoint."""

import asyncio

import pytest
from sqlalchemy import select, update
from test_pipeline import EMAIL, PASSWORD, login, run_app

from app import auth
from app.config import settings
from app.db import SessionLocal
from app.main import app
from app.models import AuthSession, User, now

PUBLIC = {("get", "/api/health"), ("post", "/api/auth/login"), ("post", "/api/auth/logout")}


@pytest.fixture(autouse=True)
def no_failures():
    auth._failures.clear()


def test_every_endpoint_needs_a_login():
    operations = {(m, p) for p, ops in app.openapi()["paths"].items() for m in ops}
    assert PUBLIC < operations and len(operations) > 20

    async def scenario(c):
        for method, path in sorted(operations - PUBLIC):
            url = path.replace("{name}", "x")
            for param in ("project_id", "request_id", "run_id"):
                url = url.replace(f"{{{param}}}", "1")
            res = await c.request(method, url)
            assert res.status_code == 401, (method, path, res.status_code)
        assert (await c.get("/api/health")).status_code == 200

    run_app(scenario, logged_in=False)


def test_login_and_logout():
    async def scenario(c):
        res = await login(c, email=" DEV@Example.com ")
        assert res.status_code == 200 and res.json()["email"] == EMAIL
        assert "password" not in res.text
        cookie = res.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=lax" in cookie
        assert (await c.get("/api/auth/me")).json()["email"] == EMAIL
        token = c.cookies[auth.COOKIE]
        assert (await c.post("/api/auth/logout")).status_code == 200
        # The session is gone on the server, not just in this browser.
        c.cookies.set(auth.COOKIE, token)
        assert (await c.get("/api/projects")).status_code == 401

    run_app(scenario, logged_in=False)


def test_bad_credentials_look_the_same():
    async def scenario(c):
        wrong = await login(c, "wrong password")
        unknown = await login(c, email="nobody@example.com")
        assert wrong.status_code == unknown.status_code == 401
        assert wrong.json() == unknown.json()

    run_app(scenario, logged_in=False)


def test_repeated_failures_are_blocked(monkeypatch):
    monkeypatch.setattr(auth, "MAX_FAILURES", 3)

    async def scenario(c):
        codes = [r.status_code for r in await asyncio.gather(*(login(c, "nope") for _ in range(5)))]
        assert sorted(codes) == [401, 401, 401, 429, 429]
        assert (await login(c)).status_code == 429

    run_app(scenario, logged_in=False)


def test_expired_session_is_refused():
    async def scenario(c):
        assert (await c.get("/api/projects")).status_code == 200
        async with SessionLocal() as db:
            await db.execute(update(AuthSession).values(expires_at=now()))
            await db.commit()
        assert (await c.get("/api/projects")).status_code == 401

    run_app(scenario)


def test_password_reset_ends_sessions():
    async def scenario(c):
        assert await auth.set_password(EMAIL, "a different password") is False
        assert (await c.get("/api/projects")).status_code == 401
        assert (await login(c)).status_code == 401
        assert (await login(c, "a different password")).status_code == 200

    run_app(scenario)


def test_secrets_are_not_stored_in_the_clear():
    async def scenario(c):
        async with SessionLocal() as db:
            assert PASSWORD not in (await db.scalar(select(User))).password_hash
            assert (await db.scalar(select(AuthSession))).token_hash != c.cookies[auth.COOKIE]
        with pytest.raises(ValueError):
            await auth.set_password("x@example.com", "short")

    run_app(scenario)


def test_writes_from_other_sites_are_refused():
    async def scenario(c):
        body = {"name": "n", "kind": "new_app", "template": "none"}
        for origin, code in (("https://evil.example", 403), ("http://localhost:9999", 403),
                             ("null", 403), (settings.cors_origins[0], 201)):
            res = await c.post("/api/projects", json=body, headers={"Origin": origin})
            assert res.status_code == code, (origin, res.text)

    run_app(scenario)
