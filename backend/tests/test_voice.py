"""Tests for POST /transcribe (fake transcriber, no network)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api import voice
from app.config import get_settings
from app.llm.openai_client import LLMError
from app.llm.transcribe import build_hint, correct_names
from app.main import app

AUDIO = b"RIFF" + b"\x00" * 4000  # big enough to count as a recording


class FakeTranscriber:
    calls: list[dict] = []
    text = "Lakshmi Chemicals uses HSN 2905."
    fail = False

    def transcribe(self, audio, filename, mime, language=None, hint=None):
        FakeTranscriber.calls.append({"mime": mime, "language": language, "hint": hint, "size": len(audio)})
        if FakeTranscriber.fail:
            raise LLMError("Couldn't transcribe the recording right now.")
        return FakeTranscriber.text


@pytest.fixture
def client(monkeypatch):
    FakeTranscriber.calls, FakeTranscriber.fail = [], False
    FakeTranscriber.text = "Lakshmi Chemicals uses HSN 2905."
    monkeypatch.setattr(voice, "build_transcriber", FakeTranscriber)
    monkeypatch.setattr(voice, "memory_names", lambda team: ["Lakshmi Chemicals", "Madhavi", "Reddy Logistics"])
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def post(c, data=AUDIO, mime="audio/wav", language="hi-IN", headers=None):
    return c.post("/transcribe", files={"audio": ("speech.wav", data, mime)},
                  data={"language": language}, headers=headers or {})


def test_transcribes_with_vocabulary_hint(client) -> None:
    r = post(client)
    assert r.status_code == 200 and r.json() == {"text": "Lakshmi Chemicals uses HSN 2905.", "language": "hi"}
    hint = FakeTranscriber.calls[0]["hint"]
    assert "Lakshmi Chemicals" in hint and "Madhavi" in hint  # memory names
    assert "Suresh" in hint and "Anjali" in hint  # team members
    assert "Accounts Payable" in hint


@pytest.mark.parametrize("lang, iso", [("auto", None), ("", None), ("en", "en"), ("pa-Guru-IN", "pa")])
def test_language_codes(client, lang, iso) -> None:
    assert post(client, language=lang).status_code == 200
    assert FakeTranscriber.calls[-1]["language"] == iso


def test_rejects_bad_uploads(client) -> None:
    assert post(client, mime="text/plain").status_code == 415
    assert post(client, data=b"tiny").status_code == 422
    assert post(client, data=b"x" * (10 * 1024 * 1024 + 10)).status_code == 413


def test_no_speech_and_service_down(client) -> None:
    FakeTranscriber.text = ""
    assert post(client).status_code == 422
    FakeTranscriber.fail = True
    r = post(client)
    assert r.status_code == 503 and "transcribe" in r.json()["detail"]


def test_requires_login(client, monkeypatch) -> None:
    monkeypatch.setenv("DEMO_ANONYMOUS", "false")
    get_settings.cache_clear()
    assert post(client).status_code == 401


def test_build_hint_dedupes_and_is_short() -> None:
    hint = build_hint("Org", "IT Support", ["Network", "network"], ["VPN", "vpn", "Vikram"])
    assert hint.count("VPN") == 1 and hint.lower().count("network") == 1 and "Vikram" in hint
    # Names come first; a very long list is cut to keep the hint short.
    long = build_hint("Org", "IT Support", ["Network"], [f"Name{i}" for i in range(300)])
    assert len(long) <= 710 and "Name0" in long


def test_correct_names_fixes_near_misses_only() -> None:
    names = ["Reddy Logistics", "Godavari Glass Works", "Kiran", "SAP B1"]
    assert correct_names("Ready Logistics sends invoices late.", names) == "Reddy Logistics sends invoices late."
    assert correct_names("Check Godavary Glass Work, please", names) == "Check Godavari Glass Works, please"
    unchanged = "We are ready to go and Kiran is ready."
    assert correct_names(unchanged, names) == unchanged  # single words / ordinary phrases untouched
    assert correct_names("Reddy Logistics again", names) == "Reddy Logistics again"


def test_transcript_is_name_corrected(client) -> None:
    FakeTranscriber.text = "Ready Logistics is late again."
    assert post(client).json()["text"] == "Reddy Logistics is late again."
