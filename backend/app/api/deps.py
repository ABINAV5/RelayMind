"""Shared request dependencies — above all, WHICH TEAM a request belongs to.

Organisation isolation rule: the memory bank used by any request is ALWAYS
looked up from the database via the caller's team, never taken from the
request body. A user of organisation A therefore can't read or write
organisation B's knowledge, even by crafting a request.

Today (before login exists) every request is treated as the demo team. When
Supabase login is added, only ``get_current_team`` changes: it will read the
logged-in user from the auth token and return *their* team.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException
from pydantic import StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.database import get_db
from app.db.models import Team, User


@dataclass(frozen=True)
class TeamContext:
    """Everything an agent needs to know about the caller's team."""

    team_id: str
    team_name: str
    organization_name: str
    bank_id: str


def get_current_team(db: Session = Depends(get_db)) -> TeamContext:
    """Resolve the caller's team (demo team until login is implemented)."""
    team = db.scalar(select(Team).where(Team.hindsight_bank_id == get_settings().hindsight_bank_id))
    if team is None:
        raise HTTPException(status_code=503, detail="Team not set up yet. Run: python -m scripts.init_db")
    return TeamContext(
        team_id=team.id,
        team_name=team.name,
        organization_name=team.organization.name,
        bank_id=team.hindsight_bank_id,
    )


def find_team_user(db: Session, team: TeamContext, name: str) -> User | None:
    """Find a user by display name, only within the caller's team."""
    return db.scalar(select(User).where(User.team_id == team.team_id, User.name == name))


# Text inputs: surrounding whitespace is stripped BEFORE length checks, so "   " is rejected.
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]
AnswerText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
FactText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=2000)]
PersonName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
