"""Knowledge map: an overview of everything a team's memory contains.

Built from Hindsight (facts, their topic tags and the entities Hindsight
extracted) plus the app database (sessions, open knowledge gaps, conflicts).
The only LLM use is classifying entity names into types (vendor, person,
system, ...); it is cached and falls back to simple rules if the LLM fails.
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Protocol

from app.agents.topics import TOPICS, Topic
from app.memory.client import Memory

logger = logging.getLogger(__name__)

ENTITY_TYPES = ("vendor", "person", "system", "regulation", "process", "other")
MAX_ENTITIES = 40
ENTITIES_PER_TOPIC = 8
_CACHE_SECONDS = 600
_type_cache: dict[str, tuple[float, str]] = {}

# Words Hindsight tags as entities that are too generic to list.
_GENERIC = {"user", "vendor", "vendors", "invoice", "invoices", "payment", "payments", "auditors",
            "interviewer", "team", "company", "month", "year"}

_VENDOR_WORDS = re.compile(r"\b(chemicals|logistics|packaging|glass|works|instruments|clearing|"
                           r"associates|ltd|pvt|industries|traders|enterprises)\b", re.I)
_SYSTEM_WORDS = re.compile(r"\b(sap|portal|icegate|excel|b1|hdfc|bank)\b", re.I)
_REGULATION_WORDS = re.compile(r"\b(gst|gstr|tds|msme|msmed|hsn|irn|section|act|43b)\b", re.I)


class LLM(Protocol):
    def generate(self, prompt: str, system: str | None = None,
                 temperature: float = 0.2, json_output: bool = False) -> str: ...


@dataclass
class KnowledgeMap:
    total_facts: int
    sessions: int
    topics: list[dict]
    entities: list[dict]
    gaps: list[dict]
    gap_topics: list[str]
    conflicts: list[dict] = field(default_factory=list)


def is_listable(name: str) -> bool:
    """Skip generic words and lowercase concepts; keep proper names and acronyms."""
    clean = name.strip()
    return bool(clean) and clean.lower() not in _GENERIC and not clean.islower() and len(clean) > 1


def entity_counts(facts: list[Memory]) -> Counter[str]:
    """Facts per entity. Case variants are merged ('lakshmi chemicals' counts towards
    'Lakshmi Chemicals'); an entity is listed only if it has a proper-name spelling."""
    display: dict[str, str] = {}
    by_key: Counter[str] = Counter()
    for m in facts:
        keys = set()
        for name in m.entities:
            clean = name.strip()
            if not clean or clean.lower() in _GENERIC:
                continue
            keys.add(clean.lower())
            if is_listable(clean):
                display.setdefault(clean.lower(), clean)
        by_key.update(keys)
    return Counter({display[k]: n for k, n in by_key.items() if k in display})


def rule_type(name: str) -> str:
    """Cheap fallback classification."""
    if _VENDOR_WORDS.search(name):
        return "vendor"
    if _REGULATION_WORDS.search(name):
        return "regulation"
    if _SYSTEM_WORDS.search(name):
        return "system"
    if re.fullmatch(r"(Mr\.?|Mrs\.?|Ms\.?)?\s*[A-Z][a-z]+( [A-Z][a-z]+)?", name):
        return "person"
    return "other"


def classify_entities(names: list[str], llm: LLM | None, domain: str = "Accounts Payable") -> dict[str, str]:
    """Entity name -> type, using a cached LLM classification with a rule fallback."""
    now = time.monotonic()
    result = {n: _type_cache[n][1] for n in names if n in _type_cache and _type_cache[n][0] > now}
    todo = [n for n in names if n not in result]
    if todo and llm is not None:
        prompt = (
            f"Classify each name from a {domain} team's knowledge base into one type: "
            f"{', '.join(ENTITY_TYPES)}. vendor = supplier company; person = individual; system = "
            "software, portal or bank platform; regulation = tax/law concept; process = business "
            "process or report.\nNames:\n" + "\n".join(f"- {n}" for n in todo)
            + '\nReturn only JSON: {"types": {"<name>": "<type>", ...}}'
        )
        try:
            data = json.loads(llm.generate(prompt, temperature=0.0, json_output=True))
            for name, kind in (data.get("types") or {}).items():
                if name in todo and kind in ENTITY_TYPES:
                    result[name] = kind
                    _type_cache[name] = (now + _CACHE_SECONDS, kind)
        except Exception as exc:  # classification is cosmetic: never fail the map
            logger.warning("Entity classification failed, using rules: %s", exc)
    for name in names:
        result.setdefault(name, rule_type(name))
    return result


def build_map(facts: list[Memory], sessions: int, gaps: list[dict], conflicts: list[dict],
              llm: LLM | None, organization: str = "", topics: tuple[Topic, ...] | None = None,
              domain_label: str = "Accounts Payable") -> KnowledgeMap:
    """Assemble the knowledge map from memory facts and app records.

    The team's own organisation is left out of the entity directory (it is not a vendor).
    """
    topics = tuple(topics) if topics else TOPICS
    by_slug = {t.slug: t for t in topics}
    topic_counts: Counter[str] = Counter()
    topic_entities: dict[str, Counter[str]] = defaultdict(Counter)
    for m in facts:
        slugs = [t.removeprefix("topic:") for t in m.tags if t.startswith("topic:")]
        for slug in slugs:
            if slug in by_slug:
                topic_counts[slug] += 1
                topic_entities[slug].update(e for e in m.entities if is_listable(e))

    counts = entity_counts(facts)
    own = organization.lower()
    top = [name for name, _ in counts.most_common(MAX_ENTITIES + 5)
           if not (own and name.lower() in own)][:MAX_ENTITIES]
    types = classify_entities(top, llm, domain_label) if top else {}

    rows = [
        {"topic": t.label, "slug": t.slug, "fact_count": topic_counts.get(t.slug, 0),
         "entities": [e for e, _ in topic_entities[t.slug].most_common(ENTITIES_PER_TOPIC)]}
        for t in topics
    ]
    rows.sort(key=lambda row: row["fact_count"], reverse=True)
    return KnowledgeMap(
        total_facts=len(facts),
        sessions=sessions,
        topics=rows,
        entities=[{"name": n, "type": types.get(n, "other"), "fact_count": counts[n]} for n in top],
        gaps=gaps,
        gap_topics=[t.label for t in topics if topic_counts.get(t.slug, 0) == 0],
        conflicts=conflicts,
    )
