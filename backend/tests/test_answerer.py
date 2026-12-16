"""Unit tests for the Answerer agent and POST /ask (fake LLM + fake memory, no network)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.agents.answerer import UNKNOWN_ANSWER, Answerer, _parse_decision, clean_fact_text
from app.api import ask as ask_api
from app.db.database import SessionLocal
from app.db.models import KnowledgeGap
from app.llm.openai_client import LLMError
from app.main import app
from app.memory.client import Memory

HSN_FACT = Memory(
    id="f1", type="world", semantic=0.82,
    text="Lakshmi Chemicals uses wrong HSN code 2915; the correct code is 2905. | Involving: Lakshmi Chemicals",
    metadata={"person": "Suresh", "session": "4", "date": "2026-11-20"},
)
OLD_DATE = Memory(
    id="f2", type="world", semantic=0.80, text="The ageing report goes to the CFO on the 5th.",
    metadata={"person": "Suresh", "session": "1", "date": "2026-11-03"},
)
NEW_DATE = Memory(
    id="f3", type="world", semantic=0.84, text="The ageing report goes to the CFO on the 7th.",
    metadata={"person": "Suresh", "session": "5", "date": "2026-11-27"},
)


class FakeMemory:
    def __init__(self, facts: list[Memory]) -> None:
        self.facts = facts
        self.queries: list[str] = []

    def recall(self, query: str) -> list[Memory]:
        self.queries.append(query)
        return self.facts


class FakeLLM:
    """Returns queued responses in order and records the prompts it was given."""

    def __init__(self, *responses: str) -> None:
        self.responses = list(responses)
        self.calls: list[dict] = []

    def generate(self, prompt, system=None, temperature=0.2, json_output=False):
        self.calls.append({"prompt": prompt, "system": system, "json": json_output})
        if not self.responses and "in_scope" in prompt:
            return '{"in_scope": true}'  # default scope check: a work question
        return self.responses.pop(0)

    @property
    def answer_calls(self) -> list[dict]:
        return [c for c in self.calls if "in_scope" not in c["prompt"]]


def decision(**kw) -> str:
    base = {"known": True, "answer": "Use HSN 2905.", "used_facts": [1], "confidence": "high"}
    return json.dumps({**base, **kw})


def make(llm: FakeLLM, facts: list[Memory]) -> Answerer:
    return Answerer(llm, FakeMemory(facts), "Accounts Payable", "Deccan Pharma")


# ---------------------------------------------------------------- Answerer
def test_answer_with_source() -> None:
    r = make(FakeLLM(decision()), [HSN_FACT]).answer("Why was my Lakshmi invoice rejected?")
    assert r.known and r.use_memory and r.confidence == "high"
    assert r.answer == "Use HSN 2905."
    [src] = r.sources
    assert (src.person, src.session, src.date) == ("Suresh", 4, "2026-11-20")
    assert src.excerpt == "Lakshmi Chemicals uses wrong HSN code 2915; the correct code is 2905."


def test_prompt_contains_only_numbered_facts_and_sources() -> None:
    llm = FakeLLM(decision())
    make(llm, [HSN_FACT]).answer("HSN for Lakshmi?")
    call = llm.calls[0]
    assert call["json"] is True
    assert "[1] (Suresh · Session 4 · 2026-11-20) Lakshmi Chemicals uses wrong HSN" in call["prompt"]
    assert "Accounts Payable team at Deccan Pharma" in call["system"]


def test_no_memories_means_unknown_without_answer_call() -> None:
    llm = FakeLLM()
    r = make(llm, []).answer("What is the maternity leave policy?")
    assert not r.known and r.answer == UNKNOWN_ANSWER and r.sources == [] and r.log_gap
    assert llm.answer_calls == []  # only the small scope check ran


def test_unrelated_low_similarity_facts_are_filtered_out() -> None:
    weak = Memory(id="w", type="world", semantic=0.30, text="Payment run is every Friday.", metadata={})
    llm = FakeLLM()
    assert not make(llm, [weak]).answer("Canteen timings?").known
    assert llm.answer_calls == []


def test_llm_says_facts_do_not_answer() -> None:
    r = make(FakeLLM(decision(known=False, used_facts=[])), [HSN_FACT]).answer("Lakshmi bank account?")
    assert not r.known and r.answer == UNKNOWN_ANSWER


@pytest.mark.parametrize("override", [{"used_facts": []}, {"used_facts": [9]}, {"confidence": "low"}])
def test_uncited_or_low_confidence_answer_is_not_shown(override: dict) -> None:
    r = make(FakeLLM(decision(**override)), [HSN_FACT]).answer("HSN?")
    assert not r.known and r.answer == UNKNOWN_ANSWER


def test_malformed_json_is_retried_once() -> None:
    llm = FakeLLM("Sure! The answer is 2905.", decision())
    r = make(llm, [HSN_FACT]).answer("HSN?")
    assert r.known and len(llm.calls) == 2


def test_malformed_json_twice_raises_llm_error() -> None:
    with pytest.raises(LLMError):
        make(FakeLLM("nope", "still nope"), [HSN_FACT]).answer("HSN?")


def test_conflicting_facts_cite_both_sessions_newest_first() -> None:
    llm = FakeLLM(decision(answer="On the 7th. Earlier, in session 1, Suresh said the 5th.", used_facts=[1, 2]))
    r = make(llm, [OLD_DATE, NEW_DATE]).answer("When does the ageing report go?")
    assert [s.session for s in r.sources] == [5, 1]


def test_superseded_fact_is_appended_with_its_source() -> None:
    llm = FakeLLM(decision(answer="It goes on the 7th.", used_facts=[2], superseded_facts=[1]))
    r = make(llm, [OLD_DATE, NEW_DATE]).answer("When does the ageing report go?")
    assert r.answer.startswith("It goes on the 7th. Note: this was updated. Earlier, Suresh said:")
    assert '"The ageing report goes to the CFO on the 5th."' in r.answer
    assert "(Session 1, 2026-11-03)" in r.answer
    assert [s.session for s in r.sources] == [5, 1]


def test_off_topic_question_is_refused_and_not_logged() -> None:
    llm = FakeLLM(decision(known=False, used_facts=[]), '{"in_scope": false}')
    r = make(llm, [HSN_FACT]).answer("What is the capital of France?")
    assert not r.known and not r.log_gap and r.answer.startswith("That's outside what RelayMind covers")


def test_unknown_work_question_is_logged_as_gap() -> None:
    r = make(FakeLLM(decision(known=False, used_facts=[])), [HSN_FACT]).answer("Lakshmi bank account?")
    assert r.log_gap


def test_scope_check_failure_keeps_the_question() -> None:
    class ScopeDown(FakeLLM):
        def generate(self, prompt, *a, **k):
            if "in_scope" in prompt:
                raise LLMError("down")
            return super().generate(prompt, *a, **k)

    r = make(ScopeDown(), []).answer("How do I pay customs duty?")
    assert r.log_gap and r.answer == UNKNOWN_ANSWER


def test_memory_off_is_plain_llm() -> None:
    mem = FakeMemory([HSN_FACT])
    llm = FakeLLM("Invoices are often rejected for GSTIN or HSN mismatches.")
    r = Answerer(llm, mem, "AP", "Org").answer("Why was my invoice rejected?", use_memory=False)
    assert not r.use_memory and r.sources == [] and r.confidence == "low"
    assert mem.queries == []  # memory was never touched
    assert llm.calls[0]["json"] is False


def test_parse_decision_tolerates_code_fences_and_string_numbers() -> None:
    raw = '```json\n{"known": true, "answer": "x", "used_facts": ["2", "[3]", "a"], "confidence": "weird"}\n```'
    d = _parse_decision(raw)
    assert d["used_facts"] == [2, 3] and d["confidence"] == "low"


def test_clean_fact_text() -> None:
    assert clean_fact_text("A fact. | Involving: X | When: Y") == "A fact."


# ---------------------------------------------------------------- POST /ask
@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    class Closable(FakeMemory):
        def close(self) -> None:
            pass

    def fake_build(team, facts=None, llm=None):
        store = Closable(fake_build.facts)
        return Answerer(fake_build.llm, store, team.team_name, team.organization_name), store

    monkeypatch.setattr(ask_api, "build_answerer", fake_build)
    with TestClient(app) as c:
        yield c, fake_build


def test_ask_endpoint_answer(client) -> None:
    c, build = client
    build.facts, build.llm = [HSN_FACT], FakeLLM(decision())
    body = c.post("/ask", json={"question": "Why was my Lakshmi invoice rejected?"}).json()
    assert body["known"] is True and body["use_memory"] is True
    assert body["sources"][0] == {
        "person": "Suresh", "session": 4, "date": "2026-11-20",
        "excerpt": "Lakshmi Chemicals uses wrong HSN code 2915; the correct code is 2905.",
    }


def test_ask_endpoint_logs_knowledge_gap(client) -> None:
    c, build = client
    build.facts, build.llm = [], FakeLLM()
    body = c.post("/ask", json={"question": "What is the maternity leave policy?", "asked_by": "Anjali"}).json()
    assert body["known"] is False and body["gap_logged"] is True
    with SessionLocal() as db:
        gap = db.scalar(select(KnowledgeGap))
        assert gap.question == "What is the maternity leave policy?" and gap.asked_by_id is not None


def test_ask_endpoint_llm_down_returns_503(client) -> None:
    c, build = client

    class DownLLM:
        def generate(self, *a, **k):
            raise LLMError("The AI model is unavailable right now.")

    build.facts, build.llm = [HSN_FACT], DownLLM()
    resp = c.post("/ask", json={"question": "HSN for Lakshmi?"})
    assert resp.status_code == 503 and "unavailable" in resp.json()["detail"]


def test_ask_endpoint_does_not_log_off_topic(client) -> None:
    c, build = client
    build.facts, build.llm = [HSN_FACT], FakeLLM(decision(known=False, used_facts=[]), '{"in_scope": false}')
    assert c.post("/ask", json={"question": "Capital of France?"}).json()["known"] is False
    with SessionLocal() as db:
        assert db.scalar(select(KnowledgeGap)) is None


def test_ask_endpoint_validates_question(client) -> None:
    c, _ = client
    assert c.post("/ask", json={"question": ""}).status_code == 422
