"""Login and organisation registration.

GET  /auth/departments   public: department types to choose from when registering
POST /auth/register      public: create an organisation + its first admin, returns a login token
POST /auth/login         public: email + password -> login token
POST /auth/activate      public: an invited member sets their own password -> login token
POST /auth/demo-login    public (if DEMO_ENABLED): one-click login into the DEMO organisation
GET  /auth/me            logged in: who am I, which organisation, which department
POST /auth/change-password  logged in
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.topics import all_departments, get_department
from app.api.deps import Principal, ShortText, principal_for, require_member
from app.config import get_settings
from app.db.database import get_db
from app.db.models import Organization, Role, Team, User
from app.memory.client import MemoryError_, MemoryStore
from app.security import (
    EMAIL_RE,
    create_token,
    hash_password,
    login_limiter,
    normalize_email,
    password_problem,
    verify_password,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


# ------------------------------------------------------------------ schemas
class DepartmentOut(BaseModel):
    slug: str
    label: str
    category: str
    description: str
    topics: list[str]


class RegisterRequest(BaseModel):
    organization_name: ShortText = Field(examples=["Sunrise Hospitals"])
    department: str = Field(examples=["clinic-front-desk"])
    description: str | None = Field(default=None, max_length=1000)
    admin_name: ShortText
    email: str = Field(max_length=255)
    password: str = Field(max_length=200)


class LoginRequest(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=200)


class ActivateRequest(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=200)


class DemoLoginRequest(BaseModel):
    role: Literal["admin", "expert", "successor"]


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(max_length=200)


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    role: str
    job_title: str | None
    must_change_password: bool


class OrganizationOut(BaseModel):
    id: str
    name: str
    description: str | None
    is_demo: bool


class DepartmentRef(BaseModel):
    slug: str
    label: str
    category: str


class MeResponse(BaseModel):
    user: UserOut
    organization: OrganizationOut
    department: DepartmentRef


class TokenResponse(MeResponse):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


# ------------------------------------------------------------------ helpers
def me_for(user: User) -> MeResponse:
    team = user.team
    org = team.organization
    dept = get_department(team.department)
    return MeResponse(
        user=UserOut(id=user.id, name=user.name, email=user.email, role=user.role.value,
                     job_title=user.job_title, must_change_password=bool(user.must_change_password)),
        organization=OrganizationOut(id=org.id, name=org.name, description=org.description,
                                     is_demo=bool(org.is_demo)),
        department=DepartmentRef(slug=dept.slug, label=dept.label, category=dept.category),
    )


def token_for(user: User) -> TokenResponse:
    token, lifetime = create_token(user.id)
    return TokenResponse(access_token=token, expires_in=lifetime, **me_for(user).model_dump())


def _check_email(email: str) -> str:
    email = normalize_email(email)
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="Please enter a valid email address.")
    return email


def _check_password(password: str) -> None:
    problem = password_problem(password)
    if problem:
        raise HTTPException(status_code=422, detail=problem)


def create_org_bank(bank_id: str, org_name: str, department_slug: str, description: str | None) -> None:
    """Create the organisation's Hindsight bank with a mission (best effort: Hindsight also
    creates banks automatically on first write, so registration never fails because of it)."""
    dept = get_department(department_slug)
    mission = (f"Preserve the practical, undocumented knowledge of the {dept.label} team at {org_name}"
               f" ({dept.description}) so successors can do the job."
               + (f" About the organisation: {description}" if description else ""))
    try:
        with MemoryStore(bank_id=bank_id) as store:
            store.ensure_bank(name=f"{org_name} · {dept.label}", mission=mission)
    except MemoryError_ as exc:
        logger.warning("Could not create bank %s now (will be created on first write): %s", bank_id, exc)


# ---------------------------------------------------------------- endpoints
@router.get("/departments", response_model=list[DepartmentOut])
def departments() -> list[DepartmentOut]:
    """Department types an admin can choose from when registering."""
    return [DepartmentOut(slug=d.slug, label=d.label, category=d.category, description=d.description,
                          topics=[t.label for t in d.topics])
            for d in sorted(all_departments().values(), key=lambda d: (d.category, d.label))]


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(body: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Create a new organisation, its knowledge space and its first admin."""
    if body.department not in all_departments():
        raise HTTPException(status_code=422, detail="Please choose a department type from the list.")
    email = _check_email(body.email)
    _check_password(body.password)
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists. Please log in.")

    dept = get_department(body.department)
    description = (body.description or "").strip() or None
    org = Organization(name=body.organization_name, description=description, is_demo=False)
    team = Team(organization=org, name=dept.label, department=dept.slug,
                hindsight_bank_id=f"org-{uuid.uuid4().hex[:16]}")
    admin = User(team=team, email=email, name=body.admin_name, role=Role.ADMIN,
                 job_title="Organisation admin", password_hash=hash_password(body.password),
                 last_login_at=datetime.now(UTC))
    db.add_all([org, team, admin])
    db.commit()
    create_org_bank(team.hindsight_bank_id, org.name, dept.slug, description)
    return token_for(admin)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Email + password login. The same message is used for every failure (no account probing)."""
    email = normalize_email(body.email)
    if login_limiter.blocked(email):
        raise HTTPException(status_code=429, detail="Too many failed attempts. Please wait 15 minutes.")
    user = db.scalar(select(User).where(User.email == email))
    if (user is not None and user.is_active and user.password_hash is None
            and not user.team.organization.is_demo):
        raise HTTPException(status_code=401, detail="Your account isn't set up yet. Choose \"Set up your "
                                                    "account\" and enter this email to create your password.")
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        login_limiter.failed(email)
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    login_limiter.succeeded(email)
    user.last_login_at = datetime.now(UTC)
    db.commit()
    return token_for(user)


@router.post("/activate", response_model=TokenResponse)
def activate(body: ActivateRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """First login of an invited member: they set their own password (no temporary passwords).

    Works only for an email an admin has added, that has no password yet, in a real
    (non-demo) organisation. Afterwards the member logs in normally.
    """
    email = normalize_email(body.email)
    if login_limiter.blocked(email):
        raise HTTPException(status_code=429, detail="Too many attempts. Please wait 15 minutes.")
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active or user.team.organization.is_demo:
        login_limiter.failed(email)
        raise HTTPException(status_code=404, detail="No invitation found for this email. Ask your admin to add you.")
    if user.password_hash is not None:
        raise HTTPException(status_code=409, detail="This account is already set up. Please log in.")
    _check_password(body.password)
    user.password_hash = hash_password(body.password)
    user.must_change_password = False
    user.last_login_at = datetime.now(UTC)
    db.commit()
    return token_for(user)


@router.post("/demo-login", response_model=TokenResponse)
def demo_login(body: DemoLoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """One-click login as a demo user. Only ever reaches the DEMO organisation."""
    settings = get_settings()
    if not settings.demo_enabled:
        raise HTTPException(status_code=404, detail="The demo is not available.")
    team = db.scalar(select(Team).join(Organization).where(
        Team.hindsight_bank_id == settings.hindsight_bank_id, Organization.is_demo.is_(True)))
    user = team and db.scalar(select(User).where(
        User.team_id == team.id, User.role == Role(body.role), User.is_active.is_(True)))
    if not user:
        raise HTTPException(status_code=503, detail="Demo data is not set up. Run: python -m scripts.init_db")
    return token_for(user)


@router.get("/me", response_model=MeResponse)
def me(principal: Principal = Depends(require_member), db: Session = Depends(get_db)) -> MeResponse:
    return me_for(db.get(User, principal.user_id))


@router.post("/change-password", status_code=204)
def change_password(body: ChangePasswordRequest, principal: Principal = Depends(require_member),
                    db: Session = Depends(get_db)) -> None:
    user = db.get(User, principal.user_id)
    if principal.via_demo_fallback or user.password_hash is None:
        raise HTTPException(status_code=400, detail="Demo accounts have no password.")
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=401, detail="Your current password is incorrect.")
    _check_password(body.new_password)
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    db.commit()


__all__ = ["router", "me_for", "token_for", "principal_for", "create_org_bank"]
