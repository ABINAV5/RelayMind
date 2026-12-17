"""Edge cases across the API: bad input, services down, crashes, double submits, empty memory."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.agents.answerer import Answerer
from app.agents.interviewer import Interviewer
from app.agents.updater import Updater
from app.api import ask as ask_api
from app.api import facts as facts_api
from app.api import interview as interview_api
from app.api import knowledge as knowledge_api
from app.db.database import SessionLocal
from app.db.models import InterviewTurn
from app.main import app
from app.memory.client import MemoryError_

DOWN = MemoryError_("Could not search memory: memory service unreachable (ConnectionError).")


class DownMemory:
    """A Hindsight that is unreachable for every operation."""

    def recall(self, *a, **k):
        raise DOWN

    def list_facts(self, *a, **k):
        raise DOWN

    def store_fact(self, *a, **k):
        raise DOWN

    def close(self):
        pass


class EmptyMemory(DownMemory):
    def recall(self, *a, **k):
        return []

    def list_facts(self, *a, **k):
        return []

    def store_fact(self, *a, **k):
        pass


class ScriptedLLM:
    def __init__(self, *responses: str) -> None:
        self.responses = list(responses)

    def generate(self, *a, **k):
        return self.responses.pop(0)


@pytest.fixture
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


# ------------------------------------------------------------- bad input
@pytest.mark.parametrize("path, body", [
    ("/ask", {"question": "     "}),                      # whitespace only
    ("/ask", {"question": "x" * 1001}),                   # too long
    ("/facts", {"text": "   hi    "}),                    # too short after stripping
    ("/facts", {"text": "x" * 4001}),
    ("/interview/answer", {"session_id": "s", "answer": "   "}),
    ("/interview/answer", {"session_id": "s", "answer": "x" * 4001}),
    ("/ask", {}),                                         # missing field
])
def test_invalid_input_is_422(client, path, body) -> None:
    assert client.post(path, json=body).status_code == 422


def test_question_is_stripped_before_use(client, monkeypatch) -> None:
    seen = {}

    class Recorder:
        def answer(self, question, use_memory=True):
            seen["q"] = question
            raise MemoryError_("stop here")

    monkeypatch.setattr(ask_api, "build_answerer", lambda team: (Recorder(), EmptyMemory()))
    client.post("/ask", json={"question": "   Who is Kiran?   "})
    assert seen["q"] == "Who is Kiran?"


# ------------------------------------------------------- memory service down
def test_ask_when_memory_down_is_503(client, monkeypatch) -> None:
    monkeypatch.setattr(ask_api, "build_answerer",
                        lambda team: (Answerer(ScriptedLLM(), DownMemory(), "AP", "Org"), DownMemory()))
    r = client.post("/ask", json={"question": "Who is Kiran?"})
    assert r.status_code == 503 and "memory" in r.json()["detail"].lower()


def test_ask_without_memory_still_works_when_memory_down(client, monkeypatch) -> None:
    monkeypatch.setattr(ask_api, "build_answerer", lambda team: (
        Answerer(ScriptedLLM("A generic answer."), DownMemory(), "AP", "Org"), DownMemory()))
    r = client.post("/ask", json={"question": "Who is Kiran?", "use_memory": False})
    assert r.status_code == 200 and r.json()["answer"] == "A generic answer."


def test_facts_when_memory_down_is_503(client, monkeypatch) -> None:
    monkeypatch.setattr(facts_api, "build_updater",
                        lambda team: (Updater(ScriptedLLM(), DownMemory(), "AP", "Org"), DownMemory()))
    assert client.post("/facts", json={"text": "Ravi is the new contact."}).status_code == 503


def test_interview_start_when_memory_down_is_503(client, monkeypatch) -> None:
    monkeypatch.setattr(interview_api, "build_interviewer",
                        lambda team: (Interviewer(ScriptedLLM(), DownMemory()), DownMemory()))
    assert client.post("/interview/start", json={}).status_code == 503


def test_knowledge_map_when_memory_down_is_503(client, monkeypatch) -> None:
    def down(team):
        raise DOWN

    monkeypatch.setattr(knowledge_api, "load_facts", down)
    assert client.get("/knowledge/map").status_code == 503


# ------------------------------------------------------- unexpected crash
def test_unexpected_error_returns_json_500(client, monkeypatch) -> None:
    def boom(team):
        raise RuntimeError("bug")

    monkeypatch.setattr(ask_api, "build_answerer", boom)
    r = client.post("/ask", json={"question": "Who is Kiran?"})
    assert r.status_code == 500
    assert r.json() == {"detail": "Something went wrong on the server. Please try again."}


# ------------------------------------------------------- double submit
def test_double_submitted_answer_is_409(client, monkeypatch) -> None:
    opening = json.dumps({"question": "Welcome back! Any customs tips?", "topic": "imports-customs"})
    turn = json.dumps({"facts": ["Duty is paid on ICEGATE."], "topic": "imports-customs", "entity": None,
                       "contradictions": [], "resolved_gaps": [], "next_question": "Next?", "next_topic": "audit"})
    monkeypatch.setattr(interview_api, "build_interviewer",
                        lambda team: (Interviewer(ScriptedLLM(opening, turn), EmptyMemory()), EmptyMemory()))
    sid = client.post("/interview/start", json={}).json()["session_id"]

    # Simulate the other (concurrent) request finishing first: it already added turn 2.
    original = Interviewer.process_answer

    def racing(self, ctx, turn_number, question, answer):
        result = original(self, ctx, turn_number, question, answer)
        with SessionLocal() as other:
            other.add(InterviewTurn(session_id=sid, turn_number=turn_number + 1, question="Next?"))
            other.commit()
        return result

    monkeypatch.setattr(Interviewer, "process_answer", racing)
    r = client.post("/interview/answer", json={"session_id": sid, "answer": "We pay on ICEGATE."})
    assert r.status_code == 409 and "already submitted" in r.json()["detail"]


# ------------------------------------------------------- empty memory
def test_empty_memory_map_and_interview(client, monkeypatch) -> None:
    monkeypatch.setattr(knowledge_api, "load_facts", lambda team: [])
    monkeypatch.setattr(knowledge_api, "entity_llm", lambda: None)
    body = client.get("/knowledge/map").json()
    assert body["total_facts"] == 0 and len(body["gap_topics"]) == 10 and body["entities"] == []

    opening = json.dumps({"question": "Welcome! What do you do day to day?", "topic": "payments"})
    monkeypatch.setattr(interview_api, "build_interviewer",
                        lambda team: (Interviewer(ScriptedLLM(opening), EmptyMemory()), EmptyMemory()))
    start = client.post("/interview/start", json={}).json()
    assert start["covered_topics"] == [] and len(start["gap_topics"]) == 10
