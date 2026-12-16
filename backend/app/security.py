"""Passwords, login tokens and login rate limiting.

- Passwords are hashed with **scrypt** (Python standard library), with a random salt per
  password. Hashes are compared in constant time. Plain passwords are never stored or logged.
- Login tokens are signed **JWTs** (HS256, ``JWT_SECRET``) carrying only the user id and an
  expiry. Role and organisation are always re-read from the database on every request, so a
  deactivated user or a role change takes effect immediately.
- Failed logins are rate-limited per email to slow down password guessing.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import threading
import time
from datetime import UTC, datetime, timedelta

import jwt

from app.config import get_settings

_SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}
MIN_PASSWORD_LENGTH = 8
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class TokenError(Exception):
    """Raised when a login token is missing, invalid or expired."""


# ----------------------------------------------------------------- passwords
def hash_password(password: str) -> str:
    """Return 'scrypt$n$r$p$salt$hash' (base64 parts)."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    b64 = lambda b: base64.b64encode(b).decode()  # noqa: E731
    return f"scrypt${_SCRYPT['n']}${_SCRYPT['r']}${_SCRYPT['p']}${b64(salt)}${b64(digest)}"


def verify_password(password: str, stored: str | None) -> bool:
    """Constant-time check of ``password`` against a stored hash (False if no hash)."""
    if not stored:
        return False
    try:
        scheme, n, r, p, salt_b64, hash_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(hash_b64)
        digest = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt_b64),
                                n=int(n), r=int(r), p=int(p), dklen=len(expected))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest, expected)


def password_problem(password: str) -> str | None:
    """Why a password is too weak, or None if it is acceptable."""
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Password must be at least {MIN_PASSWORD_LENGTH} characters."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain letters and numbers."
    return None


def temporary_password() -> str:
    """A random password an admin hands to a new member (who must change it)."""
    return f"Rm-{secrets.token_urlsafe(9)}{secrets.randbelow(10)}"


def normalize_email(email: str) -> str:
    return email.strip().lower()


# -------------------------------------------------------------------- tokens
def create_token(user_id: str) -> tuple[str, int]:
    """Signed login token for ``user_id``. Returns (token, seconds until expiry)."""
    settings = get_settings()
    lifetime = settings.token_hours * 3600
    now = datetime.now(UTC)
    payload = {"sub": user_id, "iat": now, "exp": now + timedelta(seconds=lifetime), "typ": "access"}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256"), lifetime


def decode_token(token: str) -> str:
    """Return the user id inside a valid token, else raise TokenError."""
    try:
        payload = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"],
                             options={"require": ["sub", "exp"]})
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("Your session has expired. Please log in again.") from exc
    except jwt.PyJWTError as exc:
        raise TokenError("Invalid login token. Please log in again.") from exc
    if payload.get("typ") != "access":
        raise TokenError("Invalid login token. Please log in again.")
    return str(payload["sub"])


# ------------------------------------------------------------ rate limiting
class LoginLimiter:
    """At most ``max_failures`` failed logins per email per ``window`` seconds (in memory)."""

    def __init__(self, max_failures: int = 8, window: float = 900.0) -> None:
        self.max_failures = max_failures
        self.window = window
        self._failures: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> list[float]:
        return [t for t in self._failures.get(key, []) if now - t < self.window]

    def blocked(self, email: str) -> bool:
        with self._lock:
            return len(self._recent(email, time.monotonic())) >= self.max_failures

    def failed(self, email: str) -> None:
        with self._lock:
            now = time.monotonic()
            self._failures[email] = [*self._recent(email, now), now]

    def succeeded(self, email: str) -> None:
        with self._lock:
            self._failures.pop(email, None)


login_limiter = LoginLimiter()
