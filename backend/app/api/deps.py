"""Who is calling, which organisation they belong to, and what they may do.

SECURITY RULES (enforced here, for every protected endpoint):

1. **Login token required.** ``Authorization: Bearer <token>`` (from /auth/login,
   /auth/register or /auth/demo-login). The user is re-loaded from the database on every
   request; deactivated users are rejected immediately.
2. **Organisation isolation.** The team, organisation and Hindsight memory bank are
   ALWAYS taken from the logged-in user's record, never from the request. Every query
   filters by that team, so one organisation can never read or change another's data.
3. **Roles.** Each endpoint states which roles may call it (``require_roles``):
   admin (manages the organisation and its members), expert (is interviewed / shares
   knowledge), successor (asks questions / adds updates).

Transition mode: with ``DEMO_ANONYMOUS=true`` a request WITHOUT a token acts as a demo
user of the demo organisation (never a real one), so the existing frontend keeps working
while login pages are built. It must be false in deployment.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.topics import Department, get_department
from app.config import get_settings
from app.db.database import get_db
from app.db.models import Organization, Role, Team, User
from app.security import TokenError, decode_token

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class TeamContext:
    """Everything an agent needs to know about the caller's team."""

    team_id: str
    team_name: str
    organization_name: str
    bank_id: str
    department: str = "accounts-payable"
    organization_id: str = ""
    is_demo: bool = False

    @property
    def dept(self) -> Department:
        return get_department(self.department)


@dataclass(frozen=True)
class Principal:
    """The logged-in user and their team."""

    user_id: str
    name: str
    email: str
    role: Role
    job_title: str | None
    team: TeamContext
    via_demo_fallback: bool = False  # true only for token-less requests in transition mode


def team_context(team: Team) -> TeamContext:
    org: Organization = team.organization
    return TeamContext(team_id=team.id, team_name=team.name, organization_name=org.name,
                       bank_id=team.hindsight_bank_id, department=team.department or "accounts-payable",
                       organization_id=org.id, is_demo=bool(org.is_demo))


def principal_for(user: User, demo_fallback: bool = False) -> Principal:
    return Principal(user_id=user.id, name=user.name, email=user.email, role=user.role,
                     job_title=user.job_title, team=team_context(user.team), via_demo_fallback=demo_fallback)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def _user_from_token(db: Session, token: str) -> User:
    try:
        user_id = decode_token(token)
    except TokenError as exc:
        raise _unauthorized(str(exc)) from exc
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _unauthorized("This account is no longer active. Please contact your admin.")
    return user


def _demo_user(db: Session, roles: tuple[Role, ...]) -> User | None:
    """A demo-organisation user with one of ``roles`` (first match wins; never admin)."""
    bank_id = get_settings().hindsight_bank_id
    team = db.scalar(select(Team).join(Organization).where(
        Team.hindsight_bank_id == bank_id, Organization.is_demo.is_(True)))
    if team is None:
        return None
    for role in roles:
        if role == Role.ADMIN:
            continue
        user = db.scalar(select(User).where(User.team_id == team.id, User.role == role, User.is_active.is_(True)))
        if user is not None:
            return user
    return None


def require_roles(*roles: Role) -> Callable[..., Principal]:
    """Dependency factory: the caller must be logged in with one of ``roles``."""

    def dependency(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
                   db: Session = Depends(get_db)) -> Principal:
        if credentials is None:
            if get_settings().demo_anonymous:
                user = _demo_user(db, roles)
                if user is not None:
                    return principal_for(user, demo_fallback=True)
            raise _unauthorized("Please log in.")
        user = _user_from_token(db, credentials.credentials)
        if user.role not in roles:
            allowed = ", ".join(r.value for r in roles)
            raise HTTPException(status_code=403, detail=f"This action is for: {allowed}.")
        return principal_for(user)

    return dependency


ANY_MEMBER = (Role.SUCCESSOR, Role.EXPERT, Role.ADMIN)
require_member = require_roles(*ANY_MEMBER)
require_admin = require_roles(Role.ADMIN)
require_expert = require_roles(Role.EXPERT)


def get_current_team(principal: Principal = Depends(require_member)) -> TeamContext:
    """The caller's team (any logged-in member)."""
    return principal.team


# Text inputs: surrounding whitespace is stripped BEFORE length checks, so "   " is rejected.
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]
AnswerText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
FactText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=4000)]
PersonName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
