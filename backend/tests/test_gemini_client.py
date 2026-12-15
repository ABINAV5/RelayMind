"""Tests for Gemini retry, fallback and quota cool-down (no network)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from google.genai import errors as genai_errors

from app.llm import gemini_client
from app.llm.gemini_client import GeminiClient, LLMError, _quota_cooldown

DAILY_QUOTA = (
    "429 RESOURCE_EXHAUSTED. Quota exceeded for metric: generate_content_free_tier_requests, "
    "limit: 20. Please retry in 12h34m34.96s."
)


def api_error(code: int, message: str) -> genai_errors.APIError:
    return genai_errors.APIError(code, {"error": {"code": code, "message": message, "status": ""}})


class FakeModels:
    """Scripted ``client.models``: each model name maps to a list of outcomes."""

    def __init__(self, script: dict[str, list]) -> None:
        self.script = script
        self.calls: list[str] = []

    def generate_content(self, model, contents, config):
        self.calls.append(model)
        outcome = self.script[model].pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return SimpleNamespace(text=outcome)


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(gemini_client, "_cooldown_until", {})
    monkeypatch.setattr(gemini_client.time, "sleep", lambda s: None)
    c = GeminiClient(max_retries=3)
    c.models = ["primary", "fallback"]
    return c


def use(client: GeminiClient, script: dict[str, list]) -> FakeModels:
    fake = FakeModels(script)
    client._client = SimpleNamespace(models=fake)
    return fake


def test_quota_cooldown_parses_retry_time() -> None:
    assert _quota_cooldown(api_error(429, DAILY_QUOTA)) == 3600  # capped at 1 hour
    assert _quota_cooldown(api_error(429, "RESOURCE_EXHAUSTED retry in 30.5s")) == 30.5
    assert _quota_cooldown(api_error(503, "overloaded")) is None


def test_transient_error_is_retried(client) -> None:
    fake = use(client, {"primary": [api_error(503, "overloaded"), "OK"]})
    assert client.generate("hi") == "OK"
    assert fake.calls == ["primary", "primary"]


def test_quota_exhausted_skips_to_fallback_without_retrying(client) -> None:
    fake = use(client, {"primary": [api_error(429, DAILY_QUOTA)], "fallback": ["OK", "OK again"]})
    assert client.generate("hi") == "OK"
    assert fake.calls == ["primary", "fallback"]
    # Next call skips the cooling-down primary entirely.
    assert client.generate("hi") == "OK again"
    assert fake.calls == ["primary", "fallback", "fallback"]


def test_all_models_fail_raises_friendly_error(client) -> None:
    use(client, {"primary": [api_error(400, "bad")], "fallback": [api_error(400, "bad")]})
    with pytest.raises(LLMError, match="unavailable"):
        client.generate("hi")


def test_all_quotas_exhausted_says_limit_reached(client) -> None:
    use(client, {"primary": [api_error(429, DAILY_QUOTA)], "fallback": [api_error(429, DAILY_QUOTA)]})
    with pytest.raises(LLMError, match="usage limit"):
        client.generate("hi")
