"""GET /knowledge/map — overview of the team's memory (Knowledge Map page + home stats).

Contract shared with frontend/api_client.py ``get_knowledge_map()``.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.knowledge_map import build_map
from app.agents.topics import suggested_questions, topic_coverage
from app.api.deps import TeamContext, get_current_team
from app.db.database import get_db
from app.db.models import Conflict, InterviewSession, KnowledgeGap, User
from app.llm.openai_client import OpenAIClient
from app.memory.client import MemoryError_, MemoryStore

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/knowledge", tags=["knowledge"])
MAX_GAPS = 20
MAX_CONFLICTS = 10


class TopicOut(BaseModel):
    topic: str
    slug: str
    fact_count: int
    entities: list[str]


class EntityOut(BaseModel):
    name: str
    type: str
    fact_count: int


class GapOut(BaseModel):
    question: str
    asked_by: str
    date: str


class ConflictOut(BaseModel):
    old: str
    old_source: str
    new: str
    new_source: str
    resolution: str | None
    date: str


class KnowledgeMapResponse(BaseModel):
    total_facts: int
    sessions: int
    topics: list[TopicOut]
    entities: list[EntityOut]
    gaps: list[GapOut]
    gap_topics: list[str]
    conflicts: list[ConflictOut]


def load_facts(team: TeamContext):
    """All citable facts in the team's bank (overridden in tests)."""
    with MemoryStore(bank_id=team.bank_id) as store:
        return store.list_facts()


def entity_llm():
    """LLM used to classify entity types (overridden in tests)."""
    return OpenAIClient()


@router.get("/map", response_model=KnowledgeMapResponse)
def knowledge_map(team: TeamContext = Depends(get_current_team),
                  db: Session = Depends(get_db)) -> KnowledgeMapResponse:
    """Facts per topic, entities, open knowledge gaps and recent conflicts."""
    try:
        facts = load_facts(team)
    except MemoryError_ as exc:
        logger.error("knowledge map failed: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    sessions = db.scalar(select(func.count(InterviewSession.id))
                         .where(InterviewSession.team_id == team.team_id)) or 0
    gap_rows = db.execute(
        select(KnowledgeGap, User.name).outerjoin(User, KnowledgeGap.asked_by_id == User.id)
        .where(KnowledgeGap.team_id == team.team_id, KnowledgeGap.resolved.is_(False))
        .order_by(KnowledgeGap.created_at.desc()).limit(MAX_GAPS)
    ).all()
    gaps = [{"question": g.question, "asked_by": name or "Unknown", "date": g.created_at.date().isoformat()}
            for g, name in gap_rows]
    conflict_rows = db.scalars(select(Conflict).where(Conflict.team_id == team.team_id)
                               .order_by(Conflict.created_at.desc()).limit(MAX_CONFLICTS)).all()
    conflicts = [{"old": c.old_fact, "old_source": c.old_source, "new": c.new_fact, "new_source": c.new_source,
                  "resolution": c.resolution, "date": c.created_at.date().isoformat()} for c in conflict_rows]

    result = build_map(facts, sessions, gaps, conflicts, entity_llm(), team.organization_name, team.dept.topics,
                       team.dept.label)
    return KnowledgeMapResponse(**vars(result))


class TopicStatus(BaseModel):
    slug: str
    label: str
    hint: str
    fact_count: int


class TopicsResponse(BaseModel):
    department: str
    topics: list[TopicStatus]


class Suggestion(BaseModel):
    question: str
    topic: str
    slug: str
    fact_count: int


class SuggestionsResponse(BaseModel):
    department: str
    suggestions: list[Suggestion]
    message: str | None = None


def _coverage(team: TeamContext) -> dict[str, int]:
    try:
        return topic_coverage(load_facts(team), team.dept.topics)
    except MemoryError_ as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/topics", response_model=TopicsResponse)
def topics(team: TeamContext = Depends(get_current_team)) -> TopicsResponse:
    """The department's topic checklist with how much is known about each (0 = not covered).

    Experts use it to choose what to talk about (POST /interview/start with ``topic``).
    """
    coverage = _coverage(team)
    return TopicsResponse(department=team.dept.label, topics=[
        TopicStatus(slug=t.slug, label=t.label, hint=t.hint, fact_count=coverage.get(t.slug, 0))
        for t in team.dept.topics])


@router.get("/suggestions", response_model=SuggestionsResponse)
def suggestions(team: TeamContext = Depends(get_current_team), limit: int = 6) -> SuggestionsResponse:
    """Questions a successor can ask now: example questions for topics that already have knowledge."""
    rows = suggested_questions(_coverage(team), team.dept.topics, limit=max(1, min(limit, 20)))
    message = None if rows else "No knowledge captured yet. Ask your experts to start an interview."
    return SuggestionsResponse(department=team.dept.label, suggestions=[Suggestion(**r) for r in rows],
                               message=message)
