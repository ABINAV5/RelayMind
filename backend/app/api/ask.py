"""POST /ask — the successor asks a question (Answerer agent).

Contract shared with frontend/api_client.py ``ask()``.
"""

from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.answerer import Answerer
from app.api.deps import PersonName, Question, TeamContext, find_team_user, get_current_team
from app.db.database import get_db
from app.db.models import KnowledgeGap
from app.llm.openai_client import LLMError, OpenAIClient
from app.memory.client import MemoryError_, MemoryStore

logger = logging.getLogger(__name__)
router = APIRouter(tags=["answer"])


class AskRequest(BaseModel):
    question: Question = Field(examples=["Why was the Lakshmi Chemicals invoice rejected?"])
    use_memory: bool = True
    asked_by: PersonName = "Anjali"


class SourceOut(BaseModel):
    person: str
    session: int | None
    date: str | None
    excerpt: str


class AskResponse(BaseModel):
    answer: str
    use_memory: bool
    known: bool
    confidence: Literal["high", "medium", "low"]
    sources: list[SourceOut]
    gap_logged: bool = False  # true: unanswered work question saved for the next interview


def build_answerer(team: TeamContext) -> tuple[Answerer, MemoryStore]:
    """Wire the Answerer to the caller's team bank (overridden in tests)."""
    store = MemoryStore(bank_id=team.bank_id)
    return Answerer(OpenAIClient(), store, team.team_name, team.organization_name), store


@router.post("/ask", response_model=AskResponse)
def ask(
    body: AskRequest,
    team: TeamContext = Depends(get_current_team),
    db: Session = Depends(get_db),
) -> AskResponse:
    """Answer a question from team memory (``use_memory=true``) or as a plain LLM."""
    answerer, store = build_answerer(team)
    try:
        result = answerer.answer(body.question, use_memory=body.use_memory)
    except (LLMError, MemoryError_) as exc:
        logger.error("ask failed: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    finally:
        store.close()

    if result.log_gap:
        user = find_team_user(db, team, body.asked_by)
        db.add(KnowledgeGap(team_id=team.team_id, question=body.question.strip(),
                            asked_by_id=user.id if user else None))
        db.commit()

    return AskResponse(
        answer=result.answer,
        use_memory=result.use_memory,
        known=result.known,
        confidence=result.confidence,
        sources=[SourceOut(**vars(s)) for s in result.sources],
        gap_logged=result.log_gap,
    )
