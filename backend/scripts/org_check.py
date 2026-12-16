"""Live multi-organisation check against REAL OpenAI + Hindsight, fully isolated.

Uses a temporary database file and throw-away memory banks (deleted at the end), so the
demo organisation and your real data are never touched:

1. Admin registers "Northwind Tech" (IT Support) -> its own private memory bank.
2. Admin adds an expert and a successor (temporary passwords).
3. Expert is interviewed: the first question is about an IT Support topic; the expert answers.
4. Expert shares a free-form note (several facts) outside the interview.
5. Successor asks a question -> cited answer from the expert's session.
6. A second organisation (a clinic) asks the same question -> "I don't know" (no leak).

Run from the backend folder (~1-2 minutes):
    venv\\Scripts\\python -m scripts.org_check
"""

from __future__ import annotations

import logging
import os
import sys
import tempfile
import time
from pathlib import Path

TMP_DB = Path(tempfile.gettempdir()) / "relaymind_org_check.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TMP_DB.as_posix()}"
os.environ["DEMO_ANONYMOUS"] = "false"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.db.database import SessionLocal, get_engine  # noqa: E402
from app.db.models import Organization, Team  # noqa: E402
from app.main import app  # noqa: E402
from app.memory.client import MemoryError_, MemoryStore  # noqa: E402

logging.disable(logging.WARNING)
PASSWORD = "Northwind2026"


def step(title: str) -> None:
    print(f"\n▶ {title}")


def main() -> int:
    banks: list[str] = []
    ok = True
    try:
        with TestClient(app) as c:
            h = lambda tok: {"Authorization": f"Bearer {tok}"}  # noqa: E731

            step("1. Register organisations")
            reg = c.post("/auth/register", json={
                "organization_name": "Northwind Tech", "department": "it-support",
                "description": "120-person software company in Pune", "admin_name": "Priya",
                "email": "priya@northwind.test", "password": PASSWORD}).json()
            admin = reg["access_token"]
            print(f"   ✅ {reg['organization']['name']} · {reg['department']['label']} · admin {reg['user']['name']}")
            other = c.post("/auth/register", json={
                "organization_name": "Sunrise Clinic", "department": "clinic-front-desk", "admin_name": "Rahul",
                "email": "rahul@sunrise.test", "password": PASSWORD}).json()["access_token"]
            with SessionLocal() as db:
                banks = [t.hindsight_bank_id for t in db.scalars(select(Team).join(Organization)
                                                                  .where(Organization.is_demo.is_(False)))]
            print(f"   ✅ separate memory banks: {banks}")

            step("2. Admin adds an expert and a successor")
            accounts = {}
            for name, email, role in [("Vikram", "vikram@northwind.test", "expert"),
                                      ("Meera", "meera@northwind.test", "successor")]:
                member = {"name": name, "email": email, "role": role,
                          "job_title": "IT lead" if role == "expert" else None}
                made = c.post("/org/members", headers=h(admin), json=member).json()
                login = c.post("/auth/login", json={"email": email, "password": made["temporary_password"]}).json()
                accounts[role] = login["access_token"]
                print(f"   ✅ {name} ({role}) logged in with a temporary password; must change it: "
                      f"{login['user']['must_change_password']}")
            expert, successor = accounts["expert"], accounts["successor"]

            step("3. Interview: topics come from the IT Support checklist")
            topics = c.get("/knowledge/topics", headers=h(expert)).json()
            print(f"   topics: {', '.join(t['label'] for t in topics['topics'][:5])}…")
            start = c.post("/interview/start", headers=h(expert), json={"topic": "network"}).json()
            print(f"   🎤 Session {start['session_number']}: {start['question']}")
            answer = ("Our VPN is FortiClient. If it keeps disconnecting, untick 'IPv6' in the adapter and set MTU "
                      "to 1400. Office Wi-Fi password rotates on the 1st of every month; Sanjay in admin sends it.")
            turn = c.post("/interview/answer", headers=h(expert),
                          json={"session_id": start["session_id"], "answer": answer}).json()
            print(f"   💾 saved: {turn['stored_facts']}")
            print(f"   🎤 next: {turn['next_question']}")
            end = c.post("/interview/end", headers=h(expert), json={"session_id": start["session_id"]}).json()
            print(f"   📝 summary: {end['summary'][:160]}")

            step("4. Expert shares a free-form note")
            note = c.post("/facts", headers=h(expert), json={"text": (
                "Laptop repairs go to Dell ProSupport, ticket via the Dell portal with the service tag. "
                "Spare laptops are in the cupboard behind reception; keys are with Anita.")}).json()
            print(f"   💾 {note['message']} facts: {note['facts']}")

            time.sleep(12)  # let Hindsight finish extracting the async interview answer
            step("5. Successor asks")
            q = "The VPN keeps disconnecting. What should I do?"
            r = c.post("/ask", headers=h(successor), json={"question": q}).json()
            cited = [(s["person"], s["session"]) for s in r["sources"]]
            print(f"   💬 {r['answer']}\n   📎 {cited}")
            ok &= r["known"] and any(p == "Vikram" for p, _ in cited)
            sug = c.get("/knowledge/suggestions", headers=h(successor)).json()["suggestions"]
            print(f"   💡 suggestions: {[s['question'] for s in sug]}")

            step("6. Another organisation asks the same question")
            leak = c.post("/ask", headers=h(other), json={"question": q}).json()
            print(f"   🔒 {leak['answer'][:90]}")
            ok &= not leak["known"]
    finally:
        for bank in banks:
            try:
                with MemoryStore(bank_id=bank) as store:
                    store.delete_bank()
            except MemoryError_:
                pass
        get_engine().dispose()  # release the SQLite file (Windows locks open files)
        TMP_DB.unlink(missing_ok=True)
        print(f"\n🧹 Deleted {len(banks)} test bank(s) and the temporary database")
    print("\n✅ MULTI-ORG CHECK PASSED" if ok else "\n❌ MULTI-ORG CHECK FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
