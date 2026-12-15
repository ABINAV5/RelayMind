"""Create the app database tables and the demo team/users.

Safe to run repeatedly. Run from the backend folder:
    venv\\Scripts\\python -m scripts.init_db
"""

from __future__ import annotations

from sqlalchemy import func, select

from app.config import get_settings
from app.db.database import SessionLocal, init_db, seed_demo_data
from app.db.models import User


def main() -> int:
    url = get_settings().database_url
    print(f"Database: {url.split('@')[-1]}")  # never print the password part
    init_db()
    with SessionLocal() as db:
        team = seed_demo_data(db)
        users = db.scalars(select(User).where(User.team_id == team.id)).all()
        print(f"✅ Tables ready. Team '{team.name}' -> Hindsight bank '{team.hindsight_bank_id}'")
        for u in users:
            print(f"   👤 {u.name:<7} {u.role.value:<10} {u.email}")
        print(f"   Total users: {db.scalar(select(func.count(User.id)))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
