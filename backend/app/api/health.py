"""GET /health — is every dependency reachable?

Used by the frontend sidebar ("Connected" / "Backend offline") and by the
hosting platform's health check. Results are cached briefly so frequent
polling doesn't hit Gemini/Hindsight on every request.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.config import get_settings
from app.db.database import ping_db
from app.llm.gemini_client import GeminiClient
from app.memory.client import MemoryStore

router = APIRouter(tags=["health"])

CheckStatus = Literal["ok", "error"]
_CACHE_SECONDS = 30
_cache: tuple[float, HealthResponse] | None = None


class HealthResponse(BaseModel):
    """Contract shared with frontend/api_client.py (fields are only ever added)."""

    status: Literal["ok", "degraded"]
    memory_bank: str
    llm: CheckStatus
    memory: CheckStatus
    database: CheckStatus
    errors: dict[str, str] = {}


def _check(name: str, fn: Callable[[], None], errors: dict[str, str]) -> CheckStatus:
    try:
        fn()
        return "ok"
    except Exception as exc:  # report, never crash the health endpoint
        errors[name] = str(exc)[:300]
        return "error"


def _ping_memory() -> None:
    with MemoryStore() as store:
        store.ping()


def run_checks() -> HealthResponse:
    """Run all dependency checks (uncached)."""
    errors: dict[str, str] = {}
    llm = _check("llm", lambda: GeminiClient().ping(), errors)
    memory = _check("memory", _ping_memory, errors)
    database = _check("database", ping_db, errors)
    return HealthResponse(
        status="ok" if not errors else "degraded",
        memory_bank=get_settings().hindsight_bank_id,
        llm=llm,
        memory=memory,
        database=database,
        errors=errors,
    )


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report the status of Gemini, Hindsight and the app database."""
    global _cache
    now = time.monotonic()
    if _cache is None or now - _cache[0] > _CACHE_SECONDS:
        _cache = (now, run_checks())
    return _cache[1]
