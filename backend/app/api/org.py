"""Organisation management (admin only, always scoped to the admin's own organisation).

GET   /org                               organisation details + member counts
PATCH /org                               rename / describe the organisation
GET   /org/members                       list members
POST  /org/members                       invite an expert / successor / admin by email (no password)
POST  /org/members/{id}/reset-password   clear the password: the member sets a new one via /auth/activate
PATCH /org/members/{id}                  change role / job title, deactivate or reactivate

The demo organisation is read-only here, so the public demo can't be broken.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import Principal, ShortText, require_admin
from app.db.database import get_db
from app.db.models import InterviewSession, Organization, Role, User
from app.security import EMAIL_RE, normalize_email

router = APIRouter(prefix="/org", tags=["organisation"])
MemberRole = Literal["expert", "successor", "admin"]


class OrgOut(BaseModel):
    id: str
    name: str
    description: str | None
    is_demo: bool
    department: str
    members: dict[str, int]
    interview_sessions: int


class OrgUpdate(BaseModel):
    name: ShortText | None = None
    description: str | None = Field(default=None, max_length=1000)


class MemberOut(BaseModel):
    id: str
    name: str
    email: str
    role: str
    job_title: str | None
    is_active: bool
    status: Literal["invited", "active", "inactive"]  # invited = hasn't set a password yet
    must_change_password: bool  # always false (kept for compatibility)
    last_login_at: str | None


class MemberCreate(BaseModel):
    name: ShortText
    email: str = Field(max_length=255)
    role: MemberRole
    job_title: str | None = Field(default=None, max_length=200)


class MemberCreated(BaseModel):
    member: MemberOut
    message: str  # what to tell the member (no password is ever generated)


class MemberUpdate(BaseModel):
    role: MemberRole | None = None
    job_title: str | None = Field(default=None, max_length=200)
    is_active: bool | None = None


def _member_out(u: User) -> MemberOut:
    status = "inactive" if not u.is_active else ("invited" if u.password_hash is None else "active")
    return MemberOut(id=u.id, name=u.name, email=u.email, role=u.role.value, job_title=u.job_title,
                     is_active=bool(u.is_active), status=status, must_change_password=False,
                     last_login_at=u.last_login_at.isoformat() if u.last_login_at else None)


def _own_member(db: Session, admin: Principal, member_id: str) -> User:
    """Load a member ONLY if they belong to the admin's team (404 otherwise, no leaking)."""
    user = db.get(User, member_id)
    if user is None or user.team_id != admin.team.team_id:
        raise HTTPException(status_code=404, detail="Member not found.")
    return user


def _invite_message(user: User) -> str:
    return (f"{user.name} can now open RelayMind, choose \"Set up your account\", enter {user.email} "
            "and choose their own password.")


def _not_demo(admin: Principal) -> None:
    if admin.team.is_demo:
        raise HTTPException(status_code=403, detail="The demo organisation can't be changed.")


@router.get("", response_model=OrgOut)
def get_org(admin: Principal = Depends(require_admin), db: Session = Depends(get_db)) -> OrgOut:
    org = db.get(Organization, admin.team.organization_id)
    counts = dict(db.execute(select(User.role, func.count(User.id))
                             .where(User.team_id == admin.team.team_id, User.is_active.is_(True))
                             .group_by(User.role)).all())
    sessions = db.scalar(select(func.count(InterviewSession.id))
                         .where(InterviewSession.team_id == admin.team.team_id)) or 0
    return OrgOut(id=org.id, name=org.name, description=org.description, is_demo=bool(org.is_demo),
                  department=admin.team.dept.label,
                  members={r.value: counts.get(r, 0) for r in Role}, interview_sessions=sessions)


@router.patch("", response_model=OrgOut)
def update_org(body: OrgUpdate, admin: Principal = Depends(require_admin), db: Session = Depends(get_db)) -> OrgOut:
    _not_demo(admin)
    org = db.get(Organization, admin.team.organization_id)
    if body.name is not None:
        org.name = body.name
    if body.description is not None:
        org.description = body.description.strip() or None
    db.commit()
    return get_org(admin, db)


@router.get("/members", response_model=list[MemberOut])
def list_members(admin: Principal = Depends(require_admin), db: Session = Depends(get_db)) -> list[MemberOut]:
    users = db.scalars(select(User).where(User.team_id == admin.team.team_id)
                       .order_by(User.role, User.name)).all()
    return [_member_out(u) for u in users]


@router.post("/members", response_model=MemberCreated, status_code=201)
def add_member(body: MemberCreate, admin: Principal = Depends(require_admin),
               db: Session = Depends(get_db)) -> MemberCreated:
    _not_demo(admin)
    email = normalize_email(body.email)
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="Please enter a valid email address.")
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = User(team_id=admin.team.team_id, email=email, name=body.name, role=Role(body.role),
                job_title=(body.job_title or "").strip() or None, password_hash=None)
    db.add(user)
    db.commit()
    return MemberCreated(member=_member_out(user), message=_invite_message(user))


@router.post("/members/{member_id}/reset-password", response_model=MemberCreated)
def reset_password(member_id: str, admin: Principal = Depends(require_admin),
                   db: Session = Depends(get_db)) -> MemberCreated:
    _not_demo(admin)
    user = _own_member(db, admin, member_id)
    if user.id == admin.user_id:
        raise HTTPException(status_code=400, detail="Use Account to change your own password.")
    user.password_hash = None  # back to "invited": they choose a new password via Set up account
    user.must_change_password = False
    db.commit()
    return MemberCreated(member=_member_out(user), message=_invite_message(user))


@router.patch("/members/{member_id}", response_model=MemberOut)
def update_member(member_id: str, body: MemberUpdate, admin: Principal = Depends(require_admin),
                  db: Session = Depends(get_db)) -> MemberOut:
    _not_demo(admin)
    user = _own_member(db, admin, member_id)
    if user.id == admin.user_id and (body.is_active is False or (body.role and body.role != "admin")):
        raise HTTPException(status_code=400, detail="You can't deactivate yourself or remove your own admin role.")
    if body.role is not None:
        user.role = Role(body.role)
    if body.job_title is not None:
        user.job_title = body.job_title.strip() or None
    if body.is_active is not None:
        user.is_active = body.is_active
    db.commit()
    return _member_out(user)
