"""Tests for the Interviewer agent, topic coverage and /interview/* (no network)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.agents.interviewer import InterviewContext, Interviewer
from app.agents.topics import TOPICS, gap_labels, normalize_topic, topic_coverage
from app.api import interview as interview_api
from app.db.database import SessionLocal
from app.db.models import Conflict, InterviewSession, InterviewTurn, KnowledgeGap, SessionStatus, Team
from app.llm.openai_client import LLMError
from app.main import app
from app.memory.client import Memory

OLD_REPORT = Memory(
    id="m1", type="world", semantic=0.8, text="The ageing report goes to the CFO on the 5th. | Involving: CFO",
    metadata={"person": "Suresh", "session": "1", "date": "2026-11-03"},
    tags=["person:suresh", "topic:month-end"],
)


class FakeMemory:
    def __init__(self, related: list[Memory] | None = None, all_facts: list[Memory] | None = None) -> None:
        self.related = related or []
        self.all_facts = all_facts or []
        self.stored: list[dict] = []

    def recall(self, query: str) -> list[Memory]:
        return self.related

    def list_facts(self) -> list[Memory]:
        return self.all_facts

    def store_fact(self, content, source, context=None, document_id=None, timestamp=None, wait=True):
        self.stored.append({"content": content, "source": source, "document_id": document_id, "wait": wait})

    def close(self) -> None:
        pass


class FakeLLM:
    def __init__(self, *responses: str) -> None:
        self.responses = list(responses)
        self.prompts: list[str] = []

    def generate(self, prompt, system=None, temperature=0.2, json_output=False):
        self.prompts.append(prompt)
        return self.responses.pop(0)


def turn_json(**kw) -> str:
    base = {"facts": ["The ageing report goes to the CFO on the 7th."], "topic": "month-end", "entity": "CFO",
            "contradictions": [], "resolved_gaps": [], "next_question": "Who reviews it?", "next_topic": "month-end"}
    return json.dumps({**base, **kw})


def ctx(**kw) -> InterviewContext:
    base = dict(expert="Suresh", expert_title="Senior AP Executive", organization="Deccan Pharma",
                team="Accounts Payable", session_number=6, coverage={t.slug: 1 for t in TOPICS})
    return InterviewContext(**{**base, **kw})


# ------------------------------------------------------------------- topics
def test_topic_coverage_counts_tags_and_finds_gaps() -> None:
    cov = topic_coverage([OLD_REPORT, OLD_REPORT])
    assert cov["month-end"] == 2 and cov["imports-customs"] == 0
    assert "Imports & customs duty" in gap_labels(cov) and "Month-end calendar" not in gap_labels(cov)


def test_normalize_topic() -> None:
    assert normalize_topic("GST-HSN ") == "gst-hsn" and normalize_topic("weather") == "other"


# ---------------------------------------------------------------- the agent
def test_answer_is_stored_with_metadata_and_async() -> None:
    mem = FakeMemory()
    r = Interviewer(FakeLLM(turn_json()), mem).process_answer(ctx(), 2, "When is the report due?", "On the 7th.")
    assert r.stored_facts == ["The ageing report goes to the CFO on the 7th."]
    assert r.next_question == "Who reviews it?"
    [stored] = mem.stored
    assert stored["content"] == "Interviewer: When is the report due?\nSuresh: On the 7th."
    assert stored["document_id"] == "suresh-s6-t2" and stored["wait"] is False
    assert stored["source"].session == 6 and stored["source"].topic == "month-end"


def test_contradiction_maps_to_real_fact_with_source() -> None:
    llm = FakeLLM(turn_json(contradictions=[{"existing_fact": 1, "new_statement": "It goes on the 7th."},
                                            {"existing_fact": 9, "new_statement": "invented"}]))
    r = Interviewer(llm, FakeMemory(related=[OLD_REPORT])).process_answer(ctx(), 2, "Q?", "On the 7th.")
    [c] = r.contradictions  # the invented fact number 9 is dropped
    assert c.old == "The ageing report goes to the CFO on the 5th."
    assert c.old_source == "Suresh · Session 1 · 2026-11-03"
    assert "[1] (Suresh · Session 1 · 2026-11-03)" in llm.prompts[0]


def test_answer_without_knowledge_is_not_stored() -> None:
    mem = FakeMemory()
    r = Interviewer(FakeLLM(turn_json(facts=[])), mem).process_answer(ctx(), 2, "Q?", "Not sure, skip.")
    assert r.stored_facts == [] and mem.stored == []


def test_resolved_gaps_are_indexes_into_open_gaps() -> None:
    llm = FakeLLM(turn_json(resolved_gaps=[2, 7]))
    r = Interviewer(llm, FakeMemory()).process_answer(
        ctx(open_gaps=["Canteen?", "How do I pay customs duty?"]), 2, "Q?", "Customs duty is paid via ICEGATE.")
    assert r.resolved_gaps == [1]


def test_opening_question_uses_gaps_and_highlights() -> None:
    llm = FakeLLM(json.dumps({"question": "Welcome back to session 6! How do you pay customs duty?",
                              "topic": "imports-customs"}))
    q, topic = Interviewer(llm, FakeMemory()).opening_question(
        ctx(open_gaps=["How do I pay customs duty?"]), [OLD_REPORT])
    assert topic == "imports-customs" and q.startswith("Welcome back")
    assert "How do I pay customs duty?" in llm.prompts[0] and "on the 5th" in llm.prompts[0]


def test_non_string_facts_are_dropped_and_empty_next_question_falls_back() -> None:
    llm = FakeLLM(turn_json(facts=[{"existing_fact": 1}, "Real fact."], next_question=""))
    r = Interviewer(llm, FakeMemory()).process_answer(ctx(open_gaps=["How do I pay customs duty?"]), 2, "Q?", "A.")
    assert r.stored_facts == ["Real fact."]
    assert r.next_question == 'Your successor asked: "How do I pay customs duty?" How should they handle that?'


def test_malformed_json_retried_then_error() -> None:
    with pytest.raises(LLMError):
        Interviewer(FakeLLM("oops", "still oops"), FakeMemory()).process_answer(ctx(), 2, "Q?", "A.")


def test_summary_skips_llm_when_nothing_answered() -> None:
    llm = FakeLLM()
    assert "No answers" in Interviewer(llm, FakeMemory()).summarize(ctx(history=[]))
    assert llm.prompts == []


# ------------------------------------------------------------ the endpoints
@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch):
    state = {"llm": None, "memory": FakeMemory()}

    def fake_build(team):
        return Interviewer(state["llm"], state["memory"]), state["memory"]

    monkeypatch.setattr(interview_api, "build_interviewer", fake_build)
    with TestClient(app) as c:
        yield c, state


def opening(question="Welcome back! How do you pay customs duty?") -> str:
    return json.dumps({"question": question, "topic": "imports-customs"})


def test_start_creates_next_session_number(api) -> None:
    c, state = api
    state["llm"] = FakeLLM(opening())
    body = c.post("/interview/start", json={"expert": "Suresh"}).json()
    assert body["session_number"] == 1 and body["resumed"] is False
    assert body["question"].startswith("Welcome back")
    assert "Network" in body["gap_topics"]  # demo org = IT support


def test_start_resumes_unfinished_session(api) -> None:
    c, state = api
    state["llm"] = FakeLLM(opening("First question?"))
    first = c.post("/interview/start", json={}).json()
    again = c.post("/interview/start", json={}).json()  # no LLM call needed
    assert again["resumed"] is True and again["session_id"] == first["session_id"]
    assert again["question"] == "First question?"


def test_full_interview_flow_with_contradiction_and_gap(api) -> None:
    c, state = api
    with SessionLocal() as db:
        team = db.scalar(select(Team))
        db.add(KnowledgeGap(team_id=team.id, question="How do I pay customs duty?"))
        db.commit()
    state["memory"] = FakeMemory(related=[OLD_REPORT])
    state["llm"] = FakeLLM(
        opening(),
        turn_json(contradictions=[{"existing_fact": 1, "new_statement": "It goes on the 7th."}],
                  resolved_gaps=[1], next_question="In session 1 you said the 5th, now the 7th. Which is correct?"),
        "- The ageing report goes on the 7th.",
    )
    sid = c.post("/interview/start", json={}).json()["session_id"]
    body = c.post("/interview/answer", json={"session_id": sid, "answer": "It goes on the 7th."}).json()
    assert body["contradictions"] == [{"old": "The ageing report goes to the CFO on the 5th.",
                                       "new": "It goes on the 7th.",
                                       "old_source": "Suresh · Session 1 · 2026-11-03"}]
    assert body["resolved_gaps"] == ["How do I pay customs duty?"]
    assert body["next_question"].startswith("In session 1")

    end = c.post("/interview/end", json={"session_id": sid}).json()
    assert end["facts_stored"] == 1 and "7th" in end["summary"]
    with SessionLocal() as db:
        assert db.scalar(select(Conflict)).old_source == "Suresh · Session 1 · 2026-11-03"
        assert db.scalar(select(KnowledgeGap)).resolved is True
        assert db.scalar(select(InterviewSession)).status == SessionStatus.ENDED
        turns = db.scalars(select(InterviewTurn)).all()
        assert len(turns) == 1 and turns[0].answer == "It goes on the 7th."  # pending Q removed


def test_answer_after_end_is_rejected(api) -> None:
    c, state = api
    state["llm"] = FakeLLM(opening())
    sid = c.post("/interview/start", json={}).json()["session_id"]
    c.post("/interview/end", json={"session_id": sid})
    assert c.post("/interview/answer", json={"session_id": sid, "answer": "x"}).status_code == 409


def test_unknown_session_is_404_and_unknown_topic_422(api) -> None:
    c, _ = api
    assert c.post("/interview/answer", json={"session_id": "nope", "answer": "x"}).status_code == 404
    assert c.post("/interview/start", json={"topic": "not-a-topic"}).status_code == 422


def test_llm_down_returns_503(api) -> None:
    c, state = api

    class Down:
        def generate(self, *a, **k):
            raise LLMError("The AI model is unavailable right now.")

    state["llm"] = Down()
    resp = c.post("/interview/start", json={})
    assert resp.status_code == 503 and "unavailable" in resp.json()["detail"]
