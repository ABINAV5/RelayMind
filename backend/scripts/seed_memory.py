"""Load Suresh's interview transcripts into Hindsight (Phase 2).

Each question/answer turn is stored as one memory with source metadata
(person, session, date, topic, entity), so every answer can be cited
("Suresh · Session 4 · 2026-11-20"). Each turn gets a stable document_id,
so re-running this script updates the same memories instead of duplicating them.

The matching interview sessions are also recorded in the app database, so the
Interviewer continues with session 6.

Run from the backend folder:
    venv\\Scripts\\python -m scripts.seed_memory            # load all sessions
    venv\\Scripts\\python -m scripts.seed_memory --dry-run  # show what would be stored
    venv\\Scripts\\python -m scripts.seed_memory --reset    # clean demo: wipe the bank AND live app
                                                         # data (interviews, gaps, conflicts) first
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select

from app.db.database import SessionLocal, init_db, seed_demo_data
from app.db.models import (
    Conflict,
    InterviewSession,
    InterviewTurn,
    KnowledgeGap,
    Role,
    SessionStatus,
    User,
)
from app.memory.client import FactSource, MemoryError_, MemoryStore

logging.disable(logging.WARNING)
INTERVIEWS_DIR = Path(__file__).resolve().parents[1] / "data" / "interviews"


def load_sessions() -> list[dict]:
    """Read data/interviews/session_*.json, ordered by session number."""
    sessions = [json.loads(p.read_text(encoding="utf-8")) for p in INTERVIEWS_DIR.glob("session_*.json")]
    return sorted(sessions, key=lambda s: s["session"])


def turn_content(expert: str, turn: dict) -> str:
    """The text Hindsight extracts facts from: question for context + the expert's answer."""
    return f"Interviewer: {turn['question']}\n{expert}: {turn['answer']}"


def record_session(db, session: dict, team_id: str, expert_id: str) -> None:
    """Upsert the interview session row so session numbering continues correctly."""
    started = datetime.fromisoformat(session["date"]).replace(hour=11, tzinfo=timezone.utc)
    row = db.scalar(
        select(InterviewSession).where(
            InterviewSession.expert_id == expert_id,
            InterviewSession.session_number == session["session"],
        )
    )
    if row is None:
        row = InterviewSession(team_id=team_id, expert_id=expert_id, session_number=session["session"])
        db.add(row)
    row.status = SessionStatus.ENDED
    row.facts_stored = len(session["turns"])
    row.started_at = started
    row.ended_at = started + timedelta(minutes=session.get("duration_minutes", 30))


def reset_app_data(db, team_id: str) -> None:
    """Remove everything created by live use (interviews, gaps, conflicts) for a clean demo."""
    session_ids = select(InterviewSession.id).where(InterviewSession.team_id == team_id)
    db.query(InterviewTurn).filter(InterviewTurn.session_id.in_(session_ids)).delete(synchronize_session=False)
    db.query(InterviewSession).filter(InterviewSession.team_id == team_id).delete(synchronize_session=False)
    db.query(KnowledgeGap).filter(KnowledgeGap.team_id == team_id).delete(synchronize_session=False)
    db.query(Conflict).filter(Conflict.team_id == team_id).delete(synchronize_session=False)
    db.commit()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print what would be stored")
    parser.add_argument("--reset", action="store_true", help="delete and recreate the bank first")
    args = parser.parse_args()

    sessions = load_sessions()
    total = sum(len(s["turns"]) for s in sessions)
    print(f"Found {len(sessions)} sessions, {total} interview turns in {INTERVIEWS_DIR}")

    if args.dry_run:
        for s in sessions:
            print(f"\nSession {s['session']} ({s['date']}): {s['title']}")
            for t in s["turns"]:
                print(f"  [{t['topic']:<18}] {t['entity']:<30} {t['answer'][:60]}…")
        return 0

    init_db()
    with SessionLocal() as db, MemoryStore() as store:
        team = seed_demo_data(db)
        expert = db.scalar(select(User).where(User.team_id == team.id, User.role == Role.EXPERT))
        print(f"Bank: '{store.bank_id}'  Expert: {expert.name}")

        try:
            if args.reset:
                print("Clearing live interviews, knowledge gaps and conflicts (--reset) ...")
                reset_app_data(db, team.id)
                print("Deleting existing bank (--reset) ...")
                try:
                    store.delete_bank()
                except MemoryError_:
                    pass  # bank didn't exist
            store.ensure_bank()

            done, t_start = 0, time.perf_counter()
            for s in sessions:
                date = datetime.fromisoformat(s["date"]).replace(hour=11, tzinfo=timezone.utc)
                print(f"\nSession {s['session']} ({s['date']}): {s['title']}")
                for i, turn in enumerate(s["turns"], start=1):
                    store.store_fact(
                        content=turn_content(s["expert"], turn),
                        source=FactSource(
                            person=s["expert"],
                            session=s["session"],
                            date=s["date"],
                            topic=turn["topic"],
                            entity=turn["entity"],
                        ),
                        context=f"Accounts Payable handover interview with {s['expert']}, "
                                f"session {s['session']}: {s['title']}",
                        document_id=f"{s['expert'].lower()}-s{s['session']}-t{i}",
                        timestamp=date,
                    )
                    done += 1
                    print(f"  ✅ {done:>2}/{total}  [{turn['topic']}] {turn['entity']}")
                record_session(db, s, team.id, expert.id)
                db.commit()
        except MemoryError_ as exc:
            print(f"\n❌ {exc}")
            return 1

    print(f"\n🎉 Stored {done} interview turns in {time.perf_counter() - t_start:.0f}s. "
          f"Sessions 1–{sessions[-1]['session']} recorded in the app database.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
