"""Unit tests for the Hindsight wrapper (no network)."""

from __future__ import annotations

from types import SimpleNamespace

from aiohttp import ClientResponseError

from app.memory.client import FactSource, Memory, MemoryStore, _describe, _status


def test_fact_source_metadata_drops_empty_values() -> None:
    src = FactSource(person="Suresh", session=4, date="2026-11-20", entity="Lakshmi Chemicals")
    assert src.to_metadata() == {
        "person": "Suresh",
        "session": "4",
        "date": "2026-11-20",
        "entity": "Lakshmi Chemicals",
    }


def test_fact_source_tags_are_lowercase() -> None:
    src = FactSource(person="Suresh", session=4, topic="GST-HSN", entity="Lakshmi Chemicals")
    assert src.to_tags() == [
        "person:suresh",
        "session:4",
        "topic:gst-hsn",
        "entity:lakshmi chemicals",
    ]


def test_successor_fact_has_no_session_tag() -> None:
    assert FactSource(person="Anjali").to_tags() == ["person:anjali"]


def test_source_label() -> None:
    m = Memory(id="1", text="x", type="world",
               metadata={"person": "Suresh", "session": "4", "date": "2026-11-20"})
    assert m.source_label == "Suresh · Session 4 · 2026-11-20"
    assert Memory(id="2", text="y", type="world").source_label == "Unknown"


def test_forbidden_key_gives_clear_message() -> None:
    exc = ClientResponseError(request_info=None, history=(), status=403)  # type: ignore[arg-type]
    assert _status(exc) == 403
    assert "rejected the API key" in _describe(exc, "Could not save")


def test_network_error_message() -> None:
    assert "unreachable" in _describe(ConnectionError("boom"), "Could not save")


def test_to_memory_reads_scores() -> None:
    raw = SimpleNamespace(
        id="f1", text="Lakshmi uses HSN 2915", type="world", metadata={"person": "Suresh"},
        tags=["person:suresh"], entities=None,
        scores=SimpleNamespace(final=1.0, semantic=0.77),
    )
    m = MemoryStore._to_memory(raw)
    assert (m.score, m.semantic, m.entities) == (1.0, 0.77, [])
