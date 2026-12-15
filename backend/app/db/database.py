"""Database engine and sessions.

The same code runs on SQLite (local development, default) and on Supabase
Postgres (deployment) — only ``DATABASE_URL`` in ``.env`` changes.
"""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.db.models import Base, Organization, Role, Team, User


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Create the engine once per process."""
    url = get_settings().database_url
    if url.startswith("sqlite"):
        # FastAPI serves requests from a thread pool.
        return create_engine(url, connect_args={"check_same_thread": False})
    # pool_pre_ping survives Supabase closing idle connections.
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5)


def SessionLocal() -> Session:  # noqa: N802 - conventional name
    return sessionmaker(bind=get_engine(), expire_on_commit=False)()


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create any missing tables (safe to run repeatedly)."""
    Base.metadata.create_all(get_engine())


def ping_db() -> None:
    """Raise if the database is unreachable."""
    with get_engine().connect() as conn:
        conn.execute(text("SELECT 1"))


def seed_demo_data(db: Session) -> Team:
    """Create the demo organisation, team and users if they don't exist yet.

    Demo story: a mid-sized pharma company in Hyderabad. Suresh (Accounts
    Payable, 12 years) is retiring; Anjali is his successor.
    """
    bank_id = get_settings().hindsight_bank_id
    team = db.scalar(select(Team).where(Team.hindsight_bank_id == bank_id))
    if team is None:
        org = Organization(name="Deccan Pharma Ltd, Hyderabad")
        team = Team(organization=org, name="Accounts Payable", hindsight_bank_id=bank_id)
        db.add_all([org, team])
        db.flush()

    demo_users = [
        ("suresh@demo.relaymind.app", "Suresh", Role.EXPERT, "Senior AP Executive (12 yrs, retiring)"),
        ("anjali@demo.relaymind.app", "Anjali", Role.SUCCESSOR, "AP Executive"),
        ("admin@demo.relaymind.app", "Admin", Role.ADMIN, "Finance Manager"),
    ]
    for email, name, role, title in demo_users:
        if db.scalar(select(User).where(User.email == email)) is None:
            db.add(User(team_id=team.id, email=email, name=name, role=role, job_title=title))
    db.commit()
    return team
