"""Tests for OpenAI retry, fallback, quota cool-down and temperature handling (no network)."""

from __future__ import annotations

from types import SimpleNamespace

import httpx
import openai
import pytest

from app.llm import openai_client
from app.llm.openai_client import LLMError, OpenAIClient

_REQUEST = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")


def status_error(cls, status: int, code: str = "", message: str = "error"):
    body = {"error": {"message": message, "code": code}}
    return cls(message, response=httpx.Response(status, request=_REQUEST, json=body), body=body["error"])


def reply(text: str):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


class FakeCompletions:
    """Scripted ``chat.completions``: each model maps to a list of outcomes."""

    def __init__(self, script: dict[str, list]) -> None:
        self.script = script
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        outcome = self.script[kwargs["model"]].pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return reply(outcome)


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(openai_client, "_cooldown_until", {})
    monkeypatch.setattr(openai_client, "_no_temperature", set())
    monkeypatch.setattr(openai_client.time, "sleep", lambda s: None)
    c = OpenAIClient(max_retries=3)
    c.models = ["primary", "fallback"]
    return c


def use(client: OpenAIClient, script: dict[str, list]) -> FakeCompletions:
    fake = FakeCompletions(script)
    client._client = SimpleNamespace(chat=SimpleNamespace(completions=fake))
    return fake


def test_success_sends_system_and_json_format(client) -> None:
    fake = use(client, {"primary": ['{"ok": true}']})
    assert client.generate("hi", system="be brief", json_output=True) == '{"ok": true}'
    call = fake.calls[0]
    assert call["messages"][0] == {"role": "system", "content": "be brief"}
    assert call["response_format"] == {"type": "json_object"}


def test_transient_error_is_retried(client) -> None:
    fake = use(client, {"primary": [status_error(openai.InternalServerError, 503), "OK"]})
    assert client.generate("hi") == "OK"
    assert [c["model"] for c in fake.calls] == ["primary", "primary"]


def test_network_error_is_retried(client) -> None:
    fake = use(client, {"primary": [openai.APIConnectionError(request=_REQUEST), "OK"]})
    assert client.generate("hi") == "OK"
    assert len(fake.calls) == 2


def test_quota_exhausted_skips_to_fallback_and_cools_down(client) -> None:
    quota = status_error(openai.RateLimitError, 429, code="insufficient_quota")
    fake = use(client, {"primary": [quota], "fallback": ["OK", "OK again"]})
    assert client.generate("hi") == "OK"
    assert client.generate("hi") == "OK again"
    assert [c["model"] for c in fake.calls] == ["primary", "fallback", "fallback"]


def test_temperature_rejected_is_retried_without_it(client) -> None:
    bad = status_error(openai.BadRequestError, 400, message="Unsupported value: 'temperature'")
    fake = use(client, {"primary": [bad, "OK", "OK2"]})
    assert client.generate("hi") == "OK"
    assert "temperature" in fake.calls[0] and "temperature" not in fake.calls[1]
    client.generate("hi")  # remembered for later calls
    assert "temperature" not in fake.calls[2]


def test_bad_key_gives_clear_message(client) -> None:
    auth = status_error(openai.AuthenticationError, 401)
    use(client, {"primary": [auth], "fallback": [auth]})
    with pytest.raises(LLMError, match="OPENAI_API_KEY"):
        client.generate("hi")


def test_rate_limit_everywhere_says_limit_reached(client) -> None:
    limit = status_error(openai.RateLimitError, 429, code="rate_limit_exceeded")
    use(client, {"primary": [limit] * 3, "fallback": [limit] * 3})
    with pytest.raises(LLMError, match="usage limit"):
        client.generate("hi")


def test_empty_reply_falls_back(client) -> None:
    use(client, {"primary": ["", "", ""], "fallback": ["OK"]})
    assert client.generate("hi") == "OK"
