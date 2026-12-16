"""Tests for the Updater agent and POST /facts (fake LLM + fake memory, no network)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.agents.updater import Updater
from app.api import facts as facts_api
from app.db.database import SessionLocal
from app.db.models import Conflict
from app.llm.openai_client import LLMError
from app.main import app
from app.memory.client import Memory

KIRAN = Memory(
    id="k1", type="world", semantic=0.85,
    text="Kiran is the billing contact for Lakshmi Chemicals, extension 118. | Involving: Kiran",
    metadata={"person": "Suresh", "session": "2", "date": "2026-11-06"},
)


class FakeStore:
    def __init__(self, related=None) -> None:
        self.related = related or []
        self.stored: list[dict] = []

    def recall(self, query):
        return self.related

    def store_fact(self, content, source, context=None, document_id=None, timestamp=None, wait=True):
        self.stored.append({"content": content, "source": source, "wait": wait})

    def close(self):
        pass


class FakeLLM:
    def __init__(self, *responses: str) -> None:
        self.responses = list(responses)
        self.prompts: list[str] = []

    def generate(self, prompt, system=None, temperature=0.2, json_output=False):
        self.prompts.append(prompt)
        return self.responses.pop(0)


def decision(**kw) -> str:
    base = {"is_fact": True, "reason": "", "fact": "Ravi is the new billing contact for Lakshmi Chemicals, ext. 214.",
            "topic": "contacts", "entity": "Lakshmi Chemicals",
            "conflicts": [{"existing_fact": 1, "resolution": "Billing contact changed from Kiran to Ravi."}]}
    return json.dumps({**base, **kw})


def make(llm, store) -> Updater:
    return Updater(llm, store, "Accounts Payable", "Deccan Pharma")


# ------------------------------------------------------------------- agent
def test_new_fact_is_stored_with_successor_as_source_and_conflict_flagged() -> None:
    store = FakeStore(related=[KIRAN])
    r = make(FakeLLM(decision()), store).add_fact("Lakshmi's new billing contact is Ravi, ext 214", "Anjali")
    assert r.stored and r.topic == "contacts" and r.entity == "Lakshmi Chemicals"
    [c] = r.conflicts
    assert c.old == "Kiran is the billing contact for Lakshmi Chemicals, extension 118."
    assert c.old_source == "Suresh · Session 2 · 2026-11-06"
    assert "replaces older information" in r.message
    [saved] = store.stored
    assert saved["wait"] is True
    assert saved["source"].person == "Anjali" and saved["source"].session is None
    assert "Lakshmi's new billing contact is Ravi, ext 214" in saved["content"]
    assert "Key facts:\n- Ravi is the new billing contact" in saved["content"]


def test_question_is_not_stored() -> None:
    store = FakeStore()
    r = make(FakeLLM(decision(is_fact=False, reason="This is a question.", fact="")), store) \
        .add_fact("Who is Ravi?", "Anjali")
    assert not r.stored and r.message.startswith("Not saved: This is a question.")
    assert store.stored == []


def test_invented_or_duplicate_conflict_numbers_are_dropped() -> None:
    llm = FakeLLM(decision(conflicts=[{"existing_fact": 1}, {"existing_fact": 1}, {"existing_fact": 5}, "x"]))
    r = make(llm, FakeStore(related=[KIRAN])).add_fact("Ravi is the contact now.", "Anjali")
    assert len(r.conflicts) == 1 and r.conflicts[0].resolution == "Replaced by the newer fact."


def test_fact_without_conflict() -> None:
    r = make(FakeLLM(decision(conflicts=[])), FakeStore()).add_fact("Ravi handles billing.", "Anjali")
    assert r.stored and r.conflicts == [] and r.message == "Saved to memory."


def test_malformed_json_twice_raises() -> None:
    with pytest.raises(LLMError):
        make(FakeLLM("nope", "nope"), FakeStore()).add_fact("Ravi handles billing.", "Anjali")


# ------------------------------------------------------------------ endpoint
@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch):
    state = {"llm": None, "store": FakeStore(related=[KIRAN])}

    def fake_build(team):
        return make(state["llm"], state["store"]), state["store"]

    monkeypatch.setattr(facts_api, "build_updater", fake_build)
    with TestClient(app) as c:
        yield c, state


def test_post_facts_logs_conflict(api) -> None:
    c, state = api
    state["llm"] = FakeLLM(decision())
    note = {"text": "Lakshmi's new billing contact is Ravi, ext 214", "added_by": "Anjali"}
    body = c.post("/facts", json=note).json()
    assert body["stored"] is True and body["conflicts"][0]["old_source"] == "Suresh · Session 2 · 2026-11-06"
    with SessionLocal() as db:
        row = db.scalar(select(Conflict))
        assert row.new_fact.startswith("Ravi") and row.new_source.startswith("Anjali · ")


def test_post_facts_credits_the_caller_not_the_body(api) -> None:
    c, state = api
    state["llm"] = FakeLLM(decision())
    assert c.post("/facts", json={"text": "Ravi is the contact.", "added_by": "Mallory"}).status_code == 200
    assert state["store"].stored[-1]["source"].person == "Anjali"  # the (demo) caller, not "Mallory"
    assert c.post("/facts", json={"text": "hi"}).status_code == 422


def test_post_facts_not_a_fact_logs_nothing(api) -> None:
    c, state = api
    state["llm"] = FakeLLM(decision(is_fact=False, reason="This is a greeting.", fact=""))
    body = c.post("/facts", json={"text": "Hello there team!"}).json()
    assert body["stored"] is False and body["conflicts"] == []
    with SessionLocal() as db:
        assert db.scalar(select(Conflict)) is None
