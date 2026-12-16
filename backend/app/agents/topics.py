"""Department types and their knowledge checklists.

When an admin registers an organisation they choose a department type
(``backend/data/departments.json``: 25 types such as Accounts Payable, IT Support,
Clinic Front Desk). Its topic checklist drives:

- the Interviewer: topics with no facts yet are GAPS to ask the expert about;
- the Successor's suggested questions: each topic has an example question;
- the Knowledge Map: facts per topic.

Coverage is computed from the ``topic:<slug>`` tags on the facts stored in
Hindsight, so it always reflects what the memory actually contains.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from app.memory.client import Memory

DEPARTMENTS_FILE = Path(__file__).resolve().parents[2] / "data" / "departments.json"
DEFAULT_DEPARTMENT = "accounts-payable"


@dataclass(frozen=True)
class Topic:
    slug: str
    label: str
    hint: str  # what "covered" means, given to the LLM
    ask: str = ""  # example question a successor might ask (used for suggestions)


@dataclass(frozen=True)
class Department:
    slug: str
    label: str
    category: str
    description: str
    topics: tuple[Topic, ...] = field(default_factory=tuple)

    @property
    def topic_by_slug(self) -> dict[str, Topic]:
        return {t.slug: t for t in self.topics}


@lru_cache(maxsize=1)
def all_departments() -> dict[str, Department]:
    """All department types, keyed by slug (loaded once from departments.json)."""
    data = json.loads(DEPARTMENTS_FILE.read_text(encoding="utf-8"))
    out: dict[str, Department] = {}
    for d in data["departments"]:
        topics = tuple(Topic(slug, label, hint, ask) for slug, label, hint, ask in d["topics"])
        out[d["slug"]] = Department(d["slug"], d["label"], d["category"], d["description"], topics)
    return out


def get_department(slug: str | None) -> Department:
    """The department for ``slug``, falling back to the default (never raises)."""
    deps = all_departments()
    return deps.get(slug or "", deps[DEFAULT_DEPARTMENT])


def _topics(topics: tuple[Topic, ...] | list[Topic] | None) -> tuple[Topic, ...]:
    return tuple(topics) if topics else get_department(DEFAULT_DEPARTMENT).topics


# Backwards-compatible defaults (Accounts Payable, used by the demo and older callers).
TOPICS: tuple[Topic, ...] = get_department(DEFAULT_DEPARTMENT).topics
TOPIC_BY_SLUG = {t.slug: t for t in TOPICS}


def topic_coverage(facts: list[Memory], topics=None) -> dict[str, int]:
    """Number of stored facts per checklist topic (0 = gap)."""
    counts: Counter[str] = Counter()
    for m in facts:
        for tag in m.tags:
            if tag.startswith("topic:"):
                counts[tag.removeprefix("topic:")] += 1
    return {t.slug: counts.get(t.slug, 0) for t in _topics(topics)}


def covered_labels(coverage: dict[str, int], topics=None) -> list[str]:
    by_slug = {t.slug: t for t in _topics(topics)}
    return [by_slug[s].label for s, n in coverage.items() if n > 0 and s in by_slug]


def gap_labels(coverage: dict[str, int], topics=None) -> list[str]:
    by_slug = {t.slug: t for t in _topics(topics)}
    return [by_slug[s].label for s, n in coverage.items() if n == 0 and s in by_slug]


def checklist_for_prompt(coverage: dict[str, int], topics=None) -> str:
    """'- gst-hsn (GST & HSN codes: hint): 3 facts' lines for the LLM."""
    lines = []
    for t in _topics(topics):
        n = coverage.get(t.slug, 0)
        status = "NOT COVERED" if n == 0 else f"{n} facts"
        lines.append(f"- {t.slug} ({t.label}: {t.hint}): {status}")
    return "\n".join(lines)


def normalize_topic(slug: str | None, topics=None) -> str:
    """Map the LLM's topic to a checklist slug ('other' if unknown)."""
    slug = (slug or "").strip().lower()
    return slug if slug in {t.slug for t in _topics(topics)} else "other"


def suggested_questions(coverage: dict[str, int], topics=None, limit: int = 6) -> list[dict]:
    """Example questions for topics that already have knowledge (most facts first).

    Only covered topics are suggested, so suggestions are likely to be answerable.
    """
    rows = [(coverage.get(t.slug, 0), t) for t in _topics(topics)]
    rows = [r for r in rows if r[0] > 0 and r[1].ask]
    rows.sort(key=lambda r: r[0], reverse=True)
    return [{"question": t.ask, "topic": t.label, "slug": t.slug, "fact_count": n} for n, t in rows[:limit]]
