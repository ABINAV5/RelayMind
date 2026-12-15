"""Sanity checks on the demo data files (no network)."""

from __future__ import annotations

import json

from scripts.evaluate import QUESTIONS_FILE
from scripts.seed_memory import load_sessions, turn_content

REQUIRED_TURN_KEYS = {"question", "answer", "topic", "entity"}


def test_five_sessions_in_order() -> None:
    sessions = load_sessions()
    assert [s["session"] for s in sessions] == [1, 2, 3, 4, 5]
    assert all(s["expert"] == "Suresh" for s in sessions)


def test_every_turn_is_complete() -> None:
    for s in load_sessions():
        for turn in s["turns"]:
            assert REQUIRED_TURN_KEYS <= turn.keys(), (s["session"], turn)
            assert all(turn[k].strip() for k in REQUIRED_TURN_KEYS)


def test_planted_fact_is_in_session_4() -> None:
    session_4 = load_sessions()[3]
    text = " ".join(t["answer"] for t in session_4["turns"])
    assert "Lakshmi Chemicals" in text and "2915" in text and "2905" in text


def test_turn_content_includes_question_and_expert() -> None:
    turn = {"question": "Q?", "answer": "A.", "topic": "t", "entity": "e"}
    assert turn_content("Suresh", turn) == "Interviewer: Q?\nSuresh: A."


def test_questions_file_is_consistent() -> None:
    data = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    ids = [q["id"] for q in data["questions"]]
    assert len(ids) == len(set(ids)) >= 15
    contradiction_ids = {c["id"] for c in data["contradictions"]}
    for q in data["questions"]:
        if q["category"] == "unknown":
            assert q["source_sessions"] == []
        else:
            assert q["must_mention"] and q["source_sessions"]
        if "contradiction" in q:
            assert q["contradiction"] in contradiction_ids
