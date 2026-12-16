"""App database tables (SQLAlchemy 2.0).

KNOWLEDGE IS NOT STORED HERE. Every fact lives in Hindsight. These tables
only hold exact, structured app records:

- organizations / teams: who the customer is; each team owns one Hindsight bank and has a
  department type (its topic checklist). Today each organisation has exactly one team.
- users: login identity (email + scrypt password hash) + role (admin / expert / successor)
- interview_sessions: session numbering for the Interviewer ("Session 4")
- knowledge_gaps: questions the Answerer could not answer ("I don't know")
- conflicts: old fact vs new fact, shown as alerts in the UI
- interview_turns: the transcript of live interview sessions (resume + summary)

Why not Hindsight for these? Hindsight runs LLM extraction on everything it
stores and searches by meaning; these records need exact lookups, unique
constraints and counts, and must never leak into answers as "facts".
"""

from __future__ import annotations

import enum
import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    true,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Base class for all tables."""


class Role(enum.StrEnum):
    """What a user does in RelayMind."""

    EXPERT = "expert"  # the leaving employee who is interviewed (Suresh)
    SUCCESSOR = "successor"  # the person who asks questions (Anjali)
    ADMIN = "admin"  # manages the team


class SessionStatus(enum.StrEnum):
    ACTIVE = "active"
    ENDED = "ended"


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    # The public demo organisation (one-click demo logins). Real organisations are never demo.
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    teams: Mapped[list[Team]] = relationship(back_populates="organization")


class Team(Base):
    """A department whose knowledge is captured. One team = one Hindsight bank."""

    __tablename__ = "teams"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    name: Mapped[str] = mapped_column(String(200))
    hindsight_bank_id: Mapped[str] = mapped_column(String(100), unique=True)
    # Department type slug from data/departments.json (drives the topic checklist).
    department: Mapped[str] = mapped_column(String(50), default="accounts-payable",
                                            server_default="accounts-payable")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    organization: Mapped[Organization] = relationship(back_populates="teams")
    users: Mapped[list[User]] = relationship(back_populates="team")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    role: Mapped[Role] = mapped_column(Enum(Role, native_enum=False, length=20))
    job_title: Mapped[str | None] = mapped_column(String(200))
    # Supabase Auth user id (unused: RelayMind issues its own login tokens).
    auth_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    # scrypt hash; NULL for demo users, who can only sign in through the demo login.
    password_hash: Mapped[str | None] = mapped_column(String(255))
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    team: Mapped[Team] = relationship(back_populates="users")


class InterviewSession(Base):
    __tablename__ = "interview_sessions"
    __table_args__ = (UniqueConstraint("expert_id", "session_number"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"))
    expert_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    session_number: Mapped[int] = mapped_column(Integer)
    status: Mapped[SessionStatus] = mapped_column(
        Enum(SessionStatus, native_enum=False, length=20), default=SessionStatus.ACTIVE
    )
    facts_stored: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class KnowledgeGap(Base):
    """A question the Answerer could not answer from memory."""

    __tablename__ = "knowledge_gaps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"))
    question: Mapped[str] = mapped_column(Text)
    asked_by_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Conflict(Base):
    """An older fact contradicted by a newer one (history kept, newer wins)."""

    __tablename__ = "conflicts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"))
    old_fact: Mapped[str] = mapped_column(Text)
    old_source: Mapped[str] = mapped_column(String(200))
    new_fact: Mapped[str] = mapped_column(Text)
    new_source: Mapped[str] = mapped_column(String(200))
    resolution: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class InterviewTurn(Base):
    """One question/answer exchange in a live interview session.

    This is the session transcript (app record). The knowledge in each answer
    is stored in Hindsight; this table lets a session resume and be summarised.
    """

    __tablename__ = "interview_turns"
    __table_args__ = (UniqueConstraint("session_id", "turn_number"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("interview_sessions.id"))
    turn_number: Mapped[int] = mapped_column(Integer)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str | None] = mapped_column(Text)
    topic: Mapped[str | None] = mapped_column(String(50))
    entity: Mapped[str | None] = mapped_column(String(200))
    facts_extracted: Mapped[int] = mapped_column(Integer, default=0)
    asked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
