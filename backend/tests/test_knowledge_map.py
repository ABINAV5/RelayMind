"""Tests for the knowledge map builder and GET /knowledge/map (no network)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.agents import knowledge_map as km
from app.agents.knowledge_map import build_map, classify_entities, is_listable, rule_type
from app.api import knowledge as knowledge_api
from app.db.database import SessionLocal
from app.db.models import Conflict, KnowledgeGap, Team, User
from app.main import app
from app.memory.client import Memory, _split_entities


def fact(text: str, topic: str, entities: list[str]) -> Memory:
    return Memory(id=text, text=text, type="world", tags=[f"topic:{topic}"], entities=entities,
                  metadata={"person": "Suresh", "session": "1", "date": "2026-11-03"})


FACTS = [
    fact("Lakshmi uses HSN 2915.", "gst-hsn", ["Lakshmi Chemicals", "HSN", "user"]),
    fact("Fix HSN in SAP B1.", "gst-hsn", ["Lakshmi Chemicals", "SAP B1", "invoices"]),
    fact("Kiran is the contact.", "contacts", ["Kiran", "lakshmi chemicals", "Deccan Pharma"]),
]


class FakeLLM:
    def __init__(self, response: str = "{}") -> None:
        self.response = response
        self.calls = 0

    def generate(self, prompt, system=None, temperature=0.2, json_output=False):
        self.calls += 1
        return self.response


@pytest.fixture(autouse=True)
def clear_cache(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(km, "_type_cache", {})


def test_split_entities_handles_string_and_list() -> None:
    assert _split_entities("GRN, Suresh , SAP B1") == ["GRN", "Suresh", "SAP B1"]
    assert _split_entities(["A", " B "]) == ["A", "B"] and _split_entities(None) == []


def test_generic_and_lowercase_entities_are_skipped() -> None:
    assert not is_listable("user") and not is_listable("invoices") and not is_listable("year-end")
    assert is_listable("SAP B1") and is_listable("Kiran")


def test_rule_types() -> None:
    assert rule_type("Lakshmi Chemicals") == "vendor"
    assert rule_type("GSTR-2B") == "regulation"
    assert rule_type("HDFC corporate banking portal") == "system"
    assert rule_type("Mrs. Padmaja Rao") == "person"


def test_build_map_counts_topics_entities_and_gaps() -> None:
    m = build_map(FACTS, sessions=5, gaps=[], conflicts=[], llm=None, organization="Deccan Pharma Ltd, Hyderabad")
    assert m.total_facts == 3 and m.sessions == 5
    top = m.topics[0]
    assert (top["slug"], top["fact_count"]) == ("gst-hsn", 2)
    assert top["entities"][0] == "Lakshmi Chemicals"
    names = {e["name"]: e for e in m.entities}
    assert names["Lakshmi Chemicals"]["fact_count"] == 3  # case variants merged
    assert names["Lakshmi Chemicals"]["type"] == "vendor"
    assert "Deccan Pharma" not in names and "user" not in names  # own company / generic skipped
    assert "Audits" in m.gap_topics and "GST & HSN codes" not in m.gap_topics


def test_llm_classification_is_used_and_cached() -> None:
    llm = FakeLLM(json.dumps({"types": {"Kiran": "person", "SAP B1": "system", "Bogus": "alien"}}))
    first = classify_entities(["Kiran", "SAP B1"], llm)
    second = classify_entities(["Kiran", "SAP B1"], llm)
    assert first == second == {"Kiran": "person", "SAP B1": "system"}
    assert llm.calls == 1


def test_llm_failure_falls_back_to_rules() -> None:
    assert classify_entities(["Reddy Logistics"], FakeLLM("not json")) == {"Reddy Logistics": "vendor"}


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(knowledge_api, "load_facts", lambda team: FACTS)
    monkeypatch.setattr(knowledge_api, "entity_llm", lambda: None)
    with TestClient(app) as c:
        yield c


def test_knowledge_map_endpoint(client) -> None:
    with SessionLocal() as db:
        team = db.scalar(select(Team))
        anjali = db.scalar(select(User).where(User.name == "Anjali"))
        db.add_all([
            KnowledgeGap(team_id=team.id, question="How do I pay customs duty?", asked_by_id=anjali.id),
            KnowledgeGap(team_id=team.id, question="Old resolved one", resolved=True),
            Conflict(team_id=team.id, old_fact="Kiran, ext 118", old_source="Suresh · Session 2",
                     new_fact="Ravi, ext 214", new_source="Anjali · 2026-12-16", resolution="Contact changed"),
        ])
        db.commit()
    body = client.get("/knowledge/map").json()
    assert body["total_facts"] == 3 and body["sessions"] == 0
    assert [g["question"] for g in body["gaps"]] == ["How do I pay customs duty?"]
    assert body["gaps"][0]["asked_by"] == "Anjali"
    assert body["conflicts"][0]["new"] == "Ravi, ext 214"
    assert {"topic", "slug", "fact_count", "entities"} <= body["topics"][0].keys()
    assert {"name", "type", "fact_count"} <= body["entities"][0].keys()
