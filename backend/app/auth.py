"""Login: password hashing, database sessions, and the dependencies that guard the API."""

import asyncio
import hashlib
import hmac
import secrets
import time
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy import delete, select

from app.config import settings
from app.db import SessionLocal
from app.models import AuthSession, User, now

COOKIE = "factory_session"
MIN_PASSWORD_CHARS = 10
MAX_FAILURES = 10
FAILURE_WINDOW_S = 15 * 60
_failures: dict[tuple[str, str], list[float]] = {}  # (client, email) -> failure times


def normalize_email(email: str) -> str:
    return email.strip().lower()


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=5)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)).hex(), digest)


_DUMMY_HASH = hash_password(secrets.token_hex())


def _token_hash(token: str) -> str:
    # Only the hash is stored, so a copy of the database can't be used to log in.
    return hashlib.sha256(token.encode()).hexdigest()


async def set_password(email: str, password: str) -> bool:
    """Create a user, or reset their password and end their sessions. True if created."""
    if len(password) < MIN_PASSWORD_CHARS:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_CHARS} characters")
    email = normalize_email(email)
    if "@" not in email:
        raise ValueError("Enter an email address")
    async with SessionLocal() as db:
        user = await db.scalar(select(User).where(User.email == email))
        created = user is None
        if user is None:
            db.add(User(email=email, password_hash=hash_password(password)))
        else:
            user.password_hash = hash_password(password)
            await db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
        await db.commit()
    return created


async def login(client: str, email: str, password: str) -> tuple[User, str]:
    """Check credentials and open a session. Returns the user and the cookie token."""
    email = normalize_email(email)
    key = (client, email)
    cutoff = time.monotonic() - FAILURE_WINDOW_S
    for k in [k for k, times in _failures.items() if times[-1] < cutoff]:
        del _failures[k]
    recent = [t for t in _failures.get(key, []) if t >= cutoff]
    if len(recent) >= MAX_FAILURES:
        raise HTTPException(429, "Too many failed logins; try again in 15 minutes")
    # Count the attempt before the slow hash so parallel guesses can't slip past the limit.
    _failures[key] = [*recent, time.monotonic()]

    async with SessionLocal() as db:
        user = await db.scalar(select(User).where(User.email == email))
    # Hash even for unknown emails, so response time doesn't reveal who has an account.
    stored = user.password_hash if user else _DUMMY_HASH
    ok = await asyncio.to_thread(verify_password, password, stored)
    if not user or not ok:
        raise HTTPException(401, "Wrong email or password")
    _failures.pop(key, None)

    token = secrets.token_urlsafe(32)
    async with SessionLocal() as db:
        await db.execute(delete(AuthSession).where(AuthSession.expires_at <= now()))
        db.add(AuthSession(
            token_hash=_token_hash(token),
            user_id=user.id,
            expires_at=now() + timedelta(days=settings.session_days),
        ))
        await db.commit()
    return user, token


async def logout(token: str) -> None:
    async with SessionLocal() as db:
        await db.execute(delete(AuthSession).where(AuthSession.token_hash == _token_hash(token)))
        await db.commit()


async def current_user(request: Request) -> User:
    """Reject the request unless it carries a live session cookie."""
    token = request.cookies.get(COOKIE)
    user = None
    if token:
        # Own short session: a request-scoped one would stay open for a whole live stream.
        async with SessionLocal() as db:
            user = await db.scalar(
                select(User).join(AuthSession, AuthSession.user_id == User.id).where(
                    AuthSession.token_hash == _token_hash(token), AuthSession.expires_at > now()
                )
            )
    if not user:
        raise HTTPException(401, "Not logged in")
    return user


async def check_origin(request: Request) -> None:
    """Refuse browser writes from other sites, which would carry the user's cookie."""
    origin = request.headers.get("origin")
    if request.method in ("GET", "HEAD", "OPTIONS") or origin is None:
        return
    own = f"{request.url.scheme}://{request.headers.get('host')}"  # e.g. the /docs page
    if origin != own and origin not in settings.cors_origins:
        raise HTTPException(403, "Origin not allowed")


CurrentUser = Annotated[User, Depends(current_user)]
