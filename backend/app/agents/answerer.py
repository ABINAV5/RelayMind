"""Answerer agent: answers the successor's questions from team memory, with sources.

Memory ON pipeline
------------------
1. **Recall** facts from the team's Hindsight bank (search by meaning; only
   citable facts, which carry person/session/date metadata).
2. **Pre-filter** facts whose semantic similarity is clearly unrelated.
3. **Grounded answer**: the LLM sees ONLY the numbered facts and returns JSON:
   whether the facts answer the question, the answer, and which facts it used.
   Phase 2 showed that unrelated questions still recall similar-looking facts
   (e.g. "Lakshmi's bank account number?" matches bank-change rules at 0.77),
   so this LLM check — not a score threshold — decides "I don't know".
4. **Cite**: the used fact numbers are mapped back to their sources
   (person, session, date). An answer that cites nothing is not shown.
5. **Unknown** -> honest "I don't know", and the caller logs a knowledge gap.

Memory OFF: the same question goes to the LLM with no memory at all. This is
the "before" half of the before/after demo and is clearly labelled generic.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Literal, Protocol

from app.llm.openai_client import LLMError
from app.memory.client import Memory

logger = logging.getLogger(__name__)

Confidence = Literal["high", "medium", "low"]

# Facts below this semantic similarity are never shown to the LLM. Deliberately
# low: it only removes obvious noise; the LLM makes the real relevance call.
MIN_SEMANTIC = 0.45
MAX_FACTS = 15  # Phase 3 eval: a key multi-hop fact ranked 10th, so 8 was too few

UNKNOWN_ANSWER = (
    "I don't know. This hasn't been captured from the team yet, so I won't guess. "
    "I've logged it as a knowledge gap so it can be covered in the next interview."
)


class LLM(Protocol):
    def generate(self, prompt: str, system: str | None = None,
                 temperature: float = 0.2, json_output: bool = False) -> str: ...


class Recaller(Protocol):
    def recall(self, query: str) -> list[Memory]: ...


@dataclass
class Source:
    """One cited memory, shaped like the API contract."""

    person: str
    session: int | None
    date: str | None
    excerpt: str


@dataclass
class AnswerResult:
    answer: str
    use_memory: bool
    known: bool
    confidence: Confidence
    sources: list[Source] = field(default_factory=list)


GROUNDED_SYSTEM = """You are RelayMind, a knowledge-handover assistant for the {team} team at {org}.
A new employee asks a question. You answer ONLY from the numbered memory facts below,
which were captured from experienced colleagues in handover interviews.

Rules:
1. Use only these facts. Never use general knowledge. Never guess or fill gaps.
2. If the facts do not contain the answer to the SPECIFIC question asked, set "known" to false.
   Facts on a related but different topic are NOT an answer. But when several facts TOGETHER
   answer the question (e.g. one says who is prioritised, another says why), combine them:
   that counts as known.
3. If facts disagree, trust the one with the most recent date, and briefly mention the older
   version (e.g. "Earlier, in session 1, Suresh said the 5th.").
4. Be practical and concise (1-4 sentences). Address the user as "you".
   Always give (a) the cause or rule with its exact values (codes, amounts, dates, names,
   extensions) and (b) what the user should DO, whenever the facts say it.
   Prefer the most specific facts over general ones.
5. "used_facts" lists the numbers of EVERY fact your answer relies on.
6. confidence: "high" = facts state the answer directly; "medium" = answer needs combining
   facts; "low" = facts only partly address the question.

Return only JSON:
{{"known": true|false, "answer": "...", "used_facts": [1, 2], "confidence": "high"|"medium"|"low"}}"""

GENERIC_SYSTEM = """You are a general-purpose AI assistant with no access to any company's internal
information. Answer briefly (2-4 sentences) using general knowledge only."""


class Answerer:
    """Answers questions for one team, using that team's memory."""

    def __init__(self, llm: LLM, memory: Recaller, team_name: str, organization_name: str) -> None:
        self.llm = llm
        self.memory = memory
        self.team_name = team_name
        self.organization_name = organization_name

    # ---------------------------------------------------------------- public
    def answer(self, question: str, use_memory: bool = True) -> AnswerResult:
        """Answer ``question`` (with memory, or as a plain LLM for comparison).

        Raises:
            LLMError: if the LLM is unavailable (the API turns this into a 503).
            MemoryError_: if Hindsight is unavailable.
        """
        question = question.strip()
        if not use_memory:
            return self._answer_without_memory(question)

        facts = [m for m in self.memory.recall(question) if (m.semantic or 0.0) >= MIN_SEMANTIC]
        facts = facts[:MAX_FACTS]
        if not facts:
            return self._unknown()

        decision = self._grounded_decision(question, facts)
        used = [facts[i - 1] for i in decision["used_facts"] if 1 <= i <= len(facts)]

        # Never show an answer that can't be traced to memory, or that the
        # model itself rates as only partly supported.
        if not decision["known"] or not used or decision["confidence"] == "low":
            return self._unknown()

        return AnswerResult(
            answer=decision["answer"].strip(),
            use_memory=True,
            known=True,
            confidence=decision["confidence"],
            sources=_sources(used),
        )

    # --------------------------------------------------------------- helpers
    def _grounded_decision(self, question: str, facts: list[Memory]) -> dict:
        system = GROUNDED_SYSTEM.format(team=self.team_name, org=self.organization_name)
        prompt = f"Memory facts:\n{_format_facts(facts)}\n\nQuestion: {question}"
        raw = self.llm.generate(prompt, system=system, temperature=0.1, json_output=True)
        try:
            return _parse_decision(raw)
        except ValueError:
            # One retry with an explicit reminder; models occasionally drift from JSON.
            logger.warning("Answerer got malformed JSON, retrying once")
            raw = self.llm.generate(
                prompt + "\n\nReturn ONLY the JSON object described in the rules.",
                system=system, temperature=0.0, json_output=True,
            )
            try:
                return _parse_decision(raw)
            except ValueError as exc:
                raise LLMError("The AI returned an unreadable answer. Please try again.") from exc

    def _answer_without_memory(self, question: str) -> AnswerResult:
        text = self.llm.generate(question, system=GENERIC_SYSTEM, temperature=0.3)
        return AnswerResult(answer=text, use_memory=False, known=True, confidence="low")

    @staticmethod
    def _unknown() -> AnswerResult:
        return AnswerResult(answer=UNKNOWN_ANSWER, use_memory=True, known=False, confidence="low")


# ------------------------------------------------------------------ functions
def clean_fact_text(text: str) -> str:
    """Hindsight appends ' | Involving: … | When: …' annotations; keep the sentence."""
    return text.split(" | ")[0].strip()


def _format_facts(facts: list[Memory]) -> str:
    lines = []
    for i, m in enumerate(facts, start=1):
        lines.append(f"[{i}] ({m.source_label}) {clean_fact_text(m.text)}")
    return "\n".join(lines)


def _parse_decision(raw: str) -> dict:
    """Parse and validate the LLM's JSON decision. Raises ValueError if unusable."""
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise ValueError("no JSON object")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise ValueError(str(exc)) from exc
    if not isinstance(data, dict) or "known" not in data:
        raise ValueError("missing 'known'")

    used: list[int] = []
    for item in data.get("used_facts") or []:
        try:
            used.append(int(str(item).strip("[] ")))
        except ValueError:
            continue  # ignore anything that isn't a fact number
    confidence = data.get("confidence", "low")
    return {
        "known": bool(data["known"]),
        "answer": str(data.get("answer") or ""),
        "used_facts": used,
        "confidence": confidence if confidence in ("high", "medium", "low") else "low",
    }


def _sources(memories: list[Memory]) -> list[Source]:
    """One source per (person, session), newest first, with the clearest excerpt."""
    by_key: dict[tuple[str, str | None], Source] = {}
    for m in memories:
        person = m.metadata.get("person", "Unknown")
        session = m.metadata.get("session")
        key = (person, session)
        if key not in by_key:
            by_key[key] = Source(
                person=person,
                session=int(session) if session and session.isdigit() else None,
                date=m.metadata.get("date"),
                excerpt=clean_fact_text(m.text),
            )
    return sorted(by_key.values(), key=lambda s: s.date or "", reverse=True)
