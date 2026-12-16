"""Updater agent ("Grow"): team members add knowledge in their own words.

Used by successors ("Lakshmi Chemicals' new billing contact is Ravi, ext. 214") and by
experts sharing knowledge freely, outside the guided interview (a longer note, typed
or dictated, can contain several facts).

1. **Recall** existing facts related to the new text (Hindsight).
2. **One LLM call** (JSON):
   - is this actually a fact? (questions, greetings and opinions are refused),
   - a clean standalone version of the fact, its topic and entity,
   - which existing facts it CONFLICTS with (same thing, different value).
3. **Store** the fact in Hindsight with the successor as its source. Storage is
   synchronous so the very next question can already use it.

Conflicts are not deleted: history is kept. The newer fact wins because the
Answerer prefers the most recent date and shows the older version as
"Note: this was updated. Earlier, Suresh said…".
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from app.agents.answerer import clean_fact_text
from app.agents.topics import TOPICS, Topic, normalize_topic
from app.llm.openai_client import LLMError
from app.memory.client import FactSource, Memory

logger = logging.getLogger(__name__)
RELATED_FACTS = 12


class LLM(Protocol):
    def generate(self, prompt: str, system: str | None = None,
                 temperature: float = 0.2, json_output: bool = False) -> str: ...


class Store(Protocol):
    def recall(self, query: str) -> list[Memory]: ...
    def store_fact(self, content: str, source: FactSource, context: str | None = ...,
                   document_id: str | None = ..., timestamp=..., wait: bool = ...) -> None: ...


@dataclass
class FactConflict:
    old: str
    old_source: str
    resolution: str


@dataclass
class UpdateResult:
    stored: bool
    fact: str | None  # all facts joined (kept for API compatibility)
    topic: str | None
    entity: str | None
    message: str
    conflicts: list[FactConflict] = field(default_factory=list)
    facts: list[str] = field(default_factory=list)


SYSTEM = """You maintain the shared knowledge memory of the {team} team at {org}.
A team member wants to add something they learned. You check it before it is saved."""

PROMPT = """Text from {person}: "{text}"

EXISTING memory facts that may be related (numbered, with source and date):
{facts}

Topic slugs: {topics}

Return only JSON:
{{"is_fact": true|false,
  "reason": "<if not a fact: why, in one short sentence>",
  "facts": ["<each distinct fact as one clear standalone sentence, with names and values>", ...],
  "topic": "<topic slug or other>",
  "entity": "<main vendor / system / person / process, or null>",
  "conflicts": [{{"existing_fact": <number>, "resolution": "<one sentence: what changed>"}}]}}

Rules:
- is_fact is false for questions, greetings, opinions without content, or text with no
  usable work knowledge. Do not invent details. A long note may contain several facts: list
  each one (max 10), keeping every name, number and step. Notes may be in any language (Hindi,
  Telugu, Tamil, mixed Hindi-English…): write the facts and the reason in the note's language.
- A conflict means an existing fact says something DIFFERENT about the same thing (a changed
  contact, date, amount, limit, code, process). Extra detail or a different vendor is NOT a
  conflict. The new fact is newer and replaces the old one, e.g. resolution
  "Contact for X changed from Person A (ext. 118) to Person B (ext. 214)."
- Only use numbers of facts listed above."""


class Updater:
    """Adds a successor's new facts to one team's memory."""

    def __init__(self, llm: LLM, memory: Store, team_name: str, organization_name: str,
                 topics: tuple[Topic, ...] | None = None) -> None:
        self.llm = llm
        self.memory = memory
        self.team_name = team_name
        self.organization_name = organization_name
        self.topics = tuple(topics) if topics else TOPICS

    def add_fact(self, text: str, person: str) -> UpdateResult:
        """Validate, conflict-check and store ``text`` from ``person``.

        Raises:
            LLMError / MemoryError_: if the AI or memory service is unavailable.
        """
        text = text.strip()
        related = self.memory.recall(text)[:RELATED_FACTS]
        data = self._decide(text, person, related)

        facts = [f.strip() for f in data.get("facts") or [] if isinstance(f, str) and f.strip()][:10]
        if not facts and isinstance(data.get("fact"), str) and data["fact"].strip():
            facts = [data["fact"].strip()]  # older single-fact shape
        if not data.get("is_fact") or not facts:
            reason = str(data.get("reason") or "").strip() or "It doesn't look like a fact."
            return UpdateResult(stored=False, fact=None, topic=None, entity=None,
                                message=f"Not saved: {reason} Try a statement, e.g. "
                                        "\"Our billing contact at <company> is now <name>, ext. <number>.\"")

        fact = " ".join(facts)
        topic = normalize_topic(data.get("topic"), self.topics)
        entity = (str(data["entity"]).strip() or None) if data.get("entity") else None
        conflicts = _conflicts(data.get("conflicts"), related)

        today = date.today().isoformat()
        self.memory.store_fact(
            content=f"Note from {person} ({today}):\n{text}\n\nKey facts:\n" + "\n".join(f"- {f}" for f in facts),
            source=FactSource(person=person, session=None, date=today,
                              topic=topic if topic != "other" else None, entity=entity),
            context=f"Knowledge update added by {person}, {self.team_name} team",
            wait=True,  # the next question should already see it
        )
        message = "Saved to memory."
        if conflicts:
            message += " It replaces older information; the history is kept."
        return UpdateResult(stored=True, fact=fact, topic=topic, entity=entity,
                            message=message, conflicts=conflicts, facts=facts)

    def _decide(self, text: str, person: str, related: list[Memory]) -> dict:
        prompt = PROMPT.format(
            person=person,
            text=text.replace('"', "'"),
            facts="\n".join(f"[{i}] ({m.source_label}) {clean_fact_text(m.text)}"
                            for i, m in enumerate(related, start=1)) or "(none)",
            topics=", ".join(t.slug for t in self.topics),
        )
        system = SYSTEM.format(team=self.team_name, org=self.organization_name)
        for attempt in (1, 2):
            raw = self.llm.generate(prompt if attempt == 1 else prompt + "\n\nReturn ONLY the JSON object.",
                                    system=system, temperature=0.1, json_output=True)
            data = _parse_json(raw)
            if data is not None:
                return data
            logger.warning("Updater got malformed JSON (attempt %d)", attempt)
        raise LLMError("The AI returned an unreadable response. Please try again.")


def _parse_json(raw: str) -> dict | None:
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _conflicts(items: object, related: list[Memory]) -> list[FactConflict]:
    """Map fact numbers back to real stored facts; drop invented numbers and duplicates."""
    out: list[FactConflict] = []
    seen: set[str] = set()
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            n = int(str(item.get("existing_fact")).strip("[] "))
        except ValueError:
            continue
        if not 1 <= n <= len(related) or related[n - 1].id in seen:
            continue
        old = related[n - 1]
        seen.add(old.id)
        out.append(FactConflict(old=clean_fact_text(old.text), old_source=old.source_label,
                                resolution=str(item.get("resolution") or "Replaced by the newer fact.").strip()))
    return out
