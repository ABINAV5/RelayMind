"""Tests for GET /health and the demo seed data (external services are faked)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api import health
from app.db.database import SessionLocal, seed_demo_data
from app.db.models import Role, User
from app.main import app


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(health, "_cache", None)
    monkeypatch.setattr(health.GeminiClient, "ping", lambda self: None)
    monkeypatch.setattr(health, "_ping_memory", lambda: None)
    with TestClient(app) as c:
        yield c


def test_health_all_ok(client: TestClient) -> None:
    body = client.get("/health").json()
    assert body == {
        "status": "ok",
        "memory_bank": "test-bank",
        "llm": "ok",
        "memory": "ok",
        "database": "ok",
        "errors": {},
    }


def test_health_reports_memory_failure(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> None:
        raise RuntimeError("Hindsight rejected the API key (403)")

    monkeypatch.setattr(health, "_ping_memory", broken)
    monkeypatch.setattr(health, "_cache", None)
    body = client.get("/health").json()
    assert body["status"] == "degraded"
    assert body["memory"] == "error" and body["llm"] == "ok"
    assert "403" in body["errors"]["memory"]


def test_seed_is_idempotent() -> None:
    with SessionLocal() as db:
        seed_demo_data(db)
        seed_demo_data(db)
        assert db.scalar(select(func.count(User.id))) == 3
        roles = {u.name: u.role for u in db.scalars(select(User))}
    assert roles == {"Suresh": Role.EXPERT, "Anjali": Role.SUCCESSOR, "Admin": Role.ADMIN}
