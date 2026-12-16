"""Test setup: fake settings + an in-memory database, so tests never call real services."""

from __future__ import annotations

import os

# Must be set before app modules load settings. load_dotenv() does not override
# variables that already exist, so the real .env keys are never used in tests.
os.environ.update(
    {
        "OPENAI_API_KEY": "test-openai-key",
        "HINDSIGHT_API_KEY": "test-hindsight-key",
        "HINDSIGHT_URL": "http://hindsight.invalid",
        "HINDSIGHT_BANK_ID": "test-bank",
        "DATABASE_URL": "sqlite:///:memory:",
        "JWT_SECRET": "test-secret-for-signing-login-tokens-0123456789",
        "DEMO_ENABLED": "true",
        # Older API tests call endpoints without a token (acting as demo users).
        # Auth tests switch this off to check that a token is required.
        "DEMO_ANONYMOUS": "true",
    }
)

import pytest  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import database  # noqa: E402


@pytest.fixture(autouse=True)
def in_memory_db(monkeypatch: pytest.MonkeyPatch):
    """Give every test a fresh, shared in-memory SQLite database."""
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    monkeypatch.setattr(database, "get_engine", lambda: engine)
    database.init_db()
    yield engine
    engine.dispose()
