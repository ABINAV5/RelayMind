"""Application settings, loaded once from the shared project-root ``.env``.

Both the backend and the frontend read the same ``.env`` at the repository
root, so this module resolves that path explicitly instead of relying on the
current working directory.
"""

from __future__ import annotations

import logging
import os
import secrets
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# backend/app/config.py -> parents[2] is the repository root.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
ENV_FILE = PROJECT_ROOT / ".env"


class ConfigError(RuntimeError):
    """Raised when a required setting is missing from the environment."""


@dataclass(frozen=True)
class Settings:
    """Typed, immutable application settings."""

    openai_api_key: str
    openai_primary_model: str
    openai_fallback_model: str
    openai_transcribe_model: str
    hindsight_api_key: str
    hindsight_url: str
    hindsight_bank_id: str
    backend_host: str
    backend_port: int
    database_url: str
    jwt_secret: str
    token_hours: int
    demo_enabled: bool  # one-click demo logins for the demo organisation
    demo_anonymous: bool  # requests WITHOUT a token act as demo users (transition only)


def _flag(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _jwt_secret() -> str:
    """Secret for signing login tokens. Without one, a random per-process secret is used
    (fine for local tests; everyone is logged out on restart). Always set it when deployed."""
    secret = os.getenv("JWT_SECRET", "").strip()
    if secret:
        if len(secret) < 32:
            raise ConfigError("JWT_SECRET must be at least 32 characters.")
        return secret
    logging.getLogger(__name__).warning("JWT_SECRET not set: using a temporary secret for this run.")
    return secrets.token_urlsafe(48)


def _require(name: str) -> str:
    """Return a non-empty environment variable or raise a helpful error."""
    value = os.getenv(name, "").strip()
    if not value:
        raise ConfigError(
            f"Missing required setting '{name}'. Add it to {ENV_FILE} "
            f"(see .env.example)."
        )
    return value


def _resolve_database_url(url: str) -> str:
    """Make a relative SQLite path relative to backend/, not the current directory."""
    prefix = "sqlite:///"
    if url.startswith(prefix) and not url.startswith(prefix + "/"):
        relative = url[len(prefix):]
        if relative and relative != ":memory:" and not Path(relative).is_absolute():
            return prefix + (BACKEND_DIR / relative).resolve().as_posix()
    return url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load settings from ``.env`` (once) and validate required keys."""
    load_dotenv(ENV_FILE)
    return Settings(
        openai_api_key=_require("OPENAI_API_KEY"),
        openai_primary_model=os.getenv("OPENAI_PRIMARY_MODEL", "gpt-4o-mini"),
        openai_fallback_model=os.getenv("OPENAI_FALLBACK_MODEL", "gpt-4o"),
        openai_transcribe_model=os.getenv("OPENAI_TRANSCRIBE_MODEL", "gpt-4o-mini-transcribe"),
        hindsight_api_key=_require("HINDSIGHT_API_KEY"),
        hindsight_url=_require("HINDSIGHT_URL"),
        hindsight_bank_id=os.getenv("HINDSIGHT_BANK_ID", "accounts-team"),
        backend_host=os.getenv("BACKEND_HOST", "127.0.0.1"),
        backend_port=int(os.getenv("BACKEND_PORT", "8000")),
        database_url=_resolve_database_url(
            os.getenv("DATABASE_URL", "sqlite:///./relaymind.db")
        ),
        jwt_secret=_jwt_secret(),
        token_hours=int(os.getenv("TOKEN_HOURS", "12")),
        demo_enabled=_flag("DEMO_ENABLED", True),
        demo_anonymous=_flag("DEMO_ANONYMOUS", False),
    )
