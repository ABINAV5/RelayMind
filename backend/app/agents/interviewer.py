"""Interviewer agent: captures an expert's knowledge over many short sessions.

Every turn uses memory in both directions:

1. **Recall** what is already known about the topic of the answer (Hindsight),
   plus topic coverage (which checklist topics have no facts yet) and open
   knowledge gaps (questions the successor asked that nobody could answer).
2. **One LLM call** (JSON) that, given the expert's latest answer:
   - extracts the concrete facts (shown in the UI as "Saved: …"),
   - classifies topic + entity (become Hindsight tags and source metadata),
   - detects CONTRADICTIONS with existing facts ("Earlier you said the 5th…"),
   - notes which open knowledge gaps the answer resolves,
   - chooses the next question: clarify a contradiction > dig into a follow-up >
     cover a gap topic / open question, referencing earlier sessions.
3. **Store** the answer in Hindsight with metadata (person, session, date, topic,
   entity). Storage is asynchronous so the next question appears quickly;
   Hindsight finishes extraction while the expert reads and types.

The API layer owns the database (sessions, transcript, conflicts, gaps); this
class only talks to memory and the LLM, which keeps it easy to test.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from app.agents.answerer import clean_fact_text
from app.agents.topics import TOPICS, Topic, checklist_for_prompt, normalize_topic
from app.llm.openai_client import LLMError
from app.memory.client import FactSource, Memory

logger = logging.getLogger(__name__)

RELATED_FACTS = 12


class LLM(Protocol):
    def generate(self, prompt: str, system: str | None = None,
                 temperature: float = 0.2, json_output: bool = False) -> str: ...


class Memory_(Protocol):
    def recall(self, query: str) -> list[Memory]: ...
    def store_fact(self, content: str, source: FactSource, context: str | None = ...,
                   document_id: str | None = ..., timestamp=..., wait: bool = ...) -> None: ...


@dataclass
class Contradiction:
    old: str  # the existing fact
    new: str  # what the expert just said
    old_source: str  # e.g. "Suresh · Session 1 · 2026-11-03"


@dataclass
class TurnResult:
    stored_facts: list[str]
    topic: str
    entity: str | None
    contradictions: list[Contradiction]
    resolved_gaps: list[int]  # indexes into the open_gaps list given
    next_question: str
    next_topic: str


@dataclass
class InterviewContext:
    """Everything the Interviewer needs to know about the session."""

    expert: str
    expert_title: str | None
    organization: str
    team: str
    session_number: int
    coverage: dict[str, int]
    open_gaps: list[str] = field(default_factory=list)
    history: list[tuple[str, str]] = field(default_factory=list)  # (question, answer)
    topics: tuple[Topic, ...] = ()  # the organisation's department checklist (default: Accounts Payable)
    focus_topic: str | None = None  # topic slug the expert chose to talk about, if any


SYSTEM = """You are RelayMind's interviewer. You capture the undocumented, practical knowledge of
{expert} ({title}) in the {team} team at {org}, before they leave, so that their successor can
do the job. This is interview session {session}. Be warm, brief and specific, like a sharp
colleague taking notes. Ask ONE question at a time (max 2 sentences).
Language: ask in the language the expert used in their most recent answer (English if there is none yet);
if they switch language, switch too. Write extracted facts in the language of the answer, keeping names,
numbers and codes exactly."""

OPENING = """Write the opening question for interview session {session}.

Topic checklist (facts already in memory per topic):
{checklist}

Questions the successor asked that NOBODY could answer yet (highest priority):
{gaps}

Some things {expert} said in earlier sessions:
{highlights}

Rules:
- Start with a one-line welcome to session {session} (a "welcome back" if there were earlier sessions).
{focus_rule}
- If natural, connect it to something said earlier ("Last time you mentioned X...").

Return only JSON: {{"question": "...", "topic": "<checklist slug>"}}"""

TURN = """Topic checklist (facts already in memory per topic):
{checklist}

Open successor questions nobody could answer yet (numbered):
{gaps}

EXISTING memory facts related to this answer (numbered, with source):
{facts}

Recent conversation in this session:
{history}

Latest question: {question}
{expert}'s answer: {answer}

Do the following:
1. "facts": the concrete, reusable facts in the latest answer, each a short standalone sentence
   with names and values. [] if the answer has no knowledge (e.g. "skip", "not sure").
2. "topic": the checklist slug of what the LATEST ANSWER itself is about (it may differ from the
   question's topic; "other" if none fits). "entity": the main vendor / system / person /
   process it is about, or null.
3. "contradictions": compare the new facts with the EXISTING facts. A contradiction means the SAME
   thing now has a DIFFERENT value (date, amount, limit, code, contact, step). Extra detail or a
   different vendor is NOT a contradiction. Each item: {{"existing_fact": <number>,
   "new_statement": "<what {expert} just said>"}}.
4. "resolved_gaps": numbers of open successor questions this answer now answers.
5. "next_question", in this priority order:
   a. a contradiction exists -> ask which is correct, quoting both values and naming the earlier
      session ("In session 1 you said the 5th, but now the 7th. Which is correct?");
   b. the answer mentions an exception, a vendor, a "sometimes" or a risk worth one follow-up ->
      dig deeper (max 2 follow-ups on the same thing, check the recent conversation);
   c. otherwise move on: an open successor question first, then a NOT COVERED topic. Connect to
      something said earlier when natural.
   Never ask about something the existing facts already cover well.
6. "next_topic": checklist slug of the next question.

Return only JSON in exactly this shape. Every value must come from THIS answer; "facts" is a
list of plain sentences; contradictions go ONLY in "contradictions"; "next_question" is never empty:
{{"facts": ["<fact from the latest answer>", ...],
  "topic": "<checklist slug>", "entity": "<name>" or null,
  "contradictions": [{{"existing_fact": <number>, "new_statement": "<what was just said>"}}],
  "resolved_gaps": [<number>, ...],
  "next_question": "<one question>",
  "next_topic": "<checklist slug>"}}"""

SUMMARY = """Summarise what {expert} explained in interview session {session}, for the successor,
in 2-4 short bullet points ("- ..."). Only use the transcript.

Transcript:
{transcript}"""


class Interviewer:
    """Runs interview turns for one team's memory bank."""

    def __init__(self, llm: LLM, memory: Memory_) -> None:
        self.llm = llm
        self.memory = memory

    # ---------------------------------------------------------------- public
    def opening_question(self, ctx: InterviewContext, highlights: list[Memory]) -> tuple[str, str]:
        """First question of a session. Returns (question, topic slug)."""
        focus = next((t for t in ctx.topics if t.slug == ctx.focus_topic), None)
        focus_rule = (
            f"- {ctx.expert} CHOSE to talk about \"{focus.label}\" ({focus.hint}). Ask the most useful "
            "question on that topic that the existing facts don't answer yet."
            if focus else
            "- Ask about the most valuable thing NOT yet covered: an open successor question first, "
            "otherwise a topic marked NOT COVERED."
        )
        prompt = OPENING.format(
            session=ctx.session_number,
            focus_rule=focus_rule,
            checklist=checklist_for_prompt(ctx.coverage, ctx.topics),
            gaps=_numbered(ctx.open_gaps) or "(none)",
            expert=ctx.expert,
            highlights="\n".join(f"- ({m.source_label}) {clean_fact_text(m.text)}" for m in highlights)
            or "(nothing yet: this is the first session)",
        )
        data = self._json(prompt, self._system(ctx))
        question = str(data.get("question") or "").strip()
        if not question:
            raise LLMError("The AI couldn't prepare a question. Please try again.")
        return question, normalize_topic(data.get("topic"), ctx.topics)

    def process_answer(self, ctx: InterviewContext, turn_number: int, question: str, answer: str) -> TurnResult:
        """Analyse the expert's answer, store it in memory, and pick the next question."""
        related = self.memory.recall(f"{question}\n{answer}")[:RELATED_FACTS]
        prompt = TURN.format(
            checklist=checklist_for_prompt(ctx.coverage, ctx.topics),
            gaps=_numbered(ctx.open_gaps) or "(none)",
            facts=_numbered([f"({m.source_label}) {clean_fact_text(m.text)}" for m in related]) or "(none)",
            history="\n".join(f"Q: {q}\nA: {a}" for q, a in ctx.history[-4:]) or "(this is the first answer)",
            question=question,
            expert=ctx.expert,
            answer=answer,
        )
        data = self._json(prompt, self._system(ctx))

        facts = [f.strip() for f in data.get("facts") or [] if isinstance(f, str) and f.strip()]
        topic = normalize_topic(data.get("topic"), ctx.topics)
        entity = (str(data["entity"]).strip() or None) if data.get("entity") else None
        contradictions = _contradictions(data.get("contradictions"), related, ctx.expert)
        resolved = [i - 1 for i in _ints(data.get("resolved_gaps")) if 1 <= i <= len(ctx.open_gaps)]
        next_question = str(data.get("next_question") or "").strip() or _fallback_question(ctx)

        if facts:  # only answers with real knowledge go into memory
            self.memory.store_fact(
                content=f"Interviewer: {question}\n{ctx.expert}: {answer}",
                source=FactSource(person=ctx.expert, session=ctx.session_number,
                                  date=date.today().isoformat(), topic=topic if topic != "other" else None,
                                  entity=entity),
                context=f"{ctx.team} handover interview with {ctx.expert}, session {ctx.session_number}",
                document_id=f"{ctx.expert.lower()}-s{ctx.session_number}-t{turn_number}",
                wait=False,
            )

        return TurnResult(
            stored_facts=facts,
            topic=topic,
            entity=entity,
            contradictions=contradictions,
            resolved_gaps=resolved,
            next_question=next_question,
            next_topic=normalize_topic(data.get("next_topic"), ctx.topics),
        )

    def summarize(self, ctx: InterviewContext) -> str:
        """Short bullet summary of the session (no LLM call if nothing was answered)."""
        answered = [(q, a) for q, a in ctx.history if a]
        if not answered:
            return "No answers were captured in this session."
        transcript = "\n".join(f"Q: {q}\nA: {a}" for q, a in answered)
        return self.llm.generate(
            SUMMARY.format(expert=ctx.expert, session=ctx.session_number, transcript=transcript),
            system=self._system(ctx), temperature=0.2,
        ).strip()

    # --------------------------------------------------------------- helpers
    @staticmethod
    def _system(ctx: InterviewContext) -> str:
        return SYSTEM.format(expert=ctx.expert, title=ctx.expert_title or "expert", team=ctx.team,
                             org=ctx.organization, session=ctx.session_number)

    def _json(self, prompt: str, system: str) -> dict:
        """Call the LLM for JSON, retrying once if the output is unreadable."""
        for attempt in (1, 2):
            raw = self.llm.generate(prompt if attempt == 1 else prompt + "\n\nReturn ONLY the JSON object.",
                                    system=system, temperature=0.3, json_output=True)
            data = _parse_json(raw)
            if data is not None:
                return data
            logger.warning("Interviewer got malformed JSON (attempt %d)", attempt)
        raise LLMError("The AI returned an unreadable response. Please try again.")


# ------------------------------------------------------------------ functions
def _fallback_question(ctx: InterviewContext) -> str:
    """Safe next question if the LLM returns none: an open gap, else an uncovered topic."""
    if ctx.open_gaps:
        return f"Your successor asked: \"{ctx.open_gaps[0]}\" How should they handle that?"
    labels = {t.slug: t.label for t in (ctx.topics or TOPICS)}
    for slug, count in ctx.coverage.items():
        if count == 0 and slug in labels:
            return f"What should your successor know about {labels[slug].lower()}?"
    return "Is there anything else your successor should know that we haven't covered yet?"


def _numbered(items: list[str]) -> str:
    return "\n".join(f"[{i}] {item}" for i, item in enumerate(items, start=1))


def _parse_json(raw: str) -> dict | None:
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _ints(items: object) -> list[int]:
    out: list[int] = []
    for item in items if isinstance(items, list) else []:
        try:
            out.append(int(str(item).strip("[] ")))
        except ValueError:
            continue
    return out


def _contradictions(items: object, related: list[Memory], expert: str) -> list[Contradiction]:
    """Map the LLM's fact numbers back to real stored facts (invented numbers are dropped)."""
    found: list[Contradiction] = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        idx = _ints([item.get("existing_fact")])
        new = str(item.get("new_statement") or "").strip()
        if not idx or not new or not 1 <= idx[0] <= len(related):
            continue
        old = related[idx[0] - 1]
        found.append(Contradiction(old=clean_fact_text(old.text), new=new, old_source=old.source_label))
    return found
