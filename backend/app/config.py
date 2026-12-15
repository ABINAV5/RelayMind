"""Application settings, loaded once from the shared project-root ``.env``.

Both the backend and the frontend read the same ``.env`` at the repository
root, so this module resolves that path explicitly instead of relying on the
current working directory.
"""

from __future__ import annotations

import os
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

    gemini_api_key: str
    gemini_primary_model: str
    gemini_fallback_model: str
    hindsight_api_key: str
    hindsight_url: str
    hindsight_bank_id: str
    backend_host: str
    backend_port: int
    database_url: str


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
        gemini_api_key=_require("GEMINI_API_KEY"),
        gemini_primary_model=os.getenv("GEMINI_PRIMARY_MODEL", "gemini-3.5-flash"),
        gemini_fallback_model=os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite"),
        hindsight_api_key=_require("HINDSIGHT_API_KEY"),
        hindsight_url=_require("HINDSIGHT_URL"),
        hindsight_bank_id=os.getenv("HINDSIGHT_BANK_ID", "accounts-team"),
        backend_host=os.getenv("BACKEND_HOST", "127.0.0.1"),
        backend_port=int(os.getenv("BACKEND_PORT", "8000")),
        database_url=_resolve_database_url(
            os.getenv("DATABASE_URL", "sqlite:///./relaymind.db")
        ),
    )
