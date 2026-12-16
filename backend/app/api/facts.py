"""POST /facts — a team member adds new knowledge (Updater agent, "Grow").

Contract shared with frontend/api_client.py ``add_fact()``.
"""

from __future__ import annotations

import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.updater import Updater
from app.api.deps import FactText, PersonName, Principal, TeamContext, require_member
from app.db.database import get_db
from app.db.models import Conflict
from app.llm.openai_client import LLMError, OpenAIClient
from app.memory.client import MemoryError_, MemoryStore

logger = logging.getLogger(__name__)
router = APIRouter(tags=["grow"])


class FactRequest(BaseModel):
    text: FactText = Field(examples=["Lakshmi Chemicals' new billing contact is Ravi, extension 214."])
    added_by: PersonName | None = None  # ignored: the author is the logged-in user


class ConflictOut(BaseModel):
    old: str
    old_source: str
    resolution: str


class FactResponse(BaseModel):
    stored: bool
    message: str
    fact: str | None
    topic: str | None
    entity: str | None
    conflicts: list[ConflictOut]
    facts: list[str] = []  # every fact extracted from the note


def build_updater(team: TeamContext) -> tuple[Updater, MemoryStore]:
    """Wire the Updater to the caller's team bank (overridden in tests)."""
    store = MemoryStore(bank_id=team.bank_id)
    return Updater(OpenAIClient(), store, team.team_name, team.organization_name, team.dept.topics), store


@router.post("/facts", response_model=FactResponse)
def add_fact(body: FactRequest, principal: Principal = Depends(require_member),
             db: Session = Depends(get_db)) -> FactResponse:
    """Add knowledge in your own words (successor updates, or an expert sharing freely).

    The note is credited to the logged-in user and checked against older facts.
    """
    team = principal.team
    updater, store = build_updater(team)
    try:
        result = updater.add_fact(body.text, principal.name)
    except (LLMError, MemoryError_) as exc:
        logger.error("add_fact failed: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    finally:
        store.close()

    if result.stored and result.fact:
        new_source = f"{principal.name} · {date.today().isoformat()}"
        for c in result.conflicts:
            db.add(Conflict(team_id=team.team_id, old_fact=c.old, old_source=c.old_source,
                            new_fact=result.fact, new_source=new_source, resolution=c.resolution))
        db.commit()

    return FactResponse(
        stored=result.stored, message=result.message, fact=result.fact, topic=result.topic,
        entity=result.entity, conflicts=[ConflictOut(**vars(c)) for c in result.conflicts],
        facts=result.facts,
    )
