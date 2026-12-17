"""One command to get RelayMind demo-ready.

1. Checks the OpenAI and Hindsight keys.
2. Shows what live data would be erased (interviews, knowledge gaps, conflicts,
   facts added by the successor) and stops unless --yes is given.
3. Resets the demo memory bank and reloads Ravi's first interview (Nimbus Software, IT support).
4. Smoke-tests the demo moments end to end:
   - the VPN fix (MTU 1400) cites Ravi, session 1,
   - the Airtel contact (Deepak) is answered from memory,
   - an unknown work question (Teams phone numbers) gets "I don't know" and would be logged.
5. Optionally warms a running backend (--warm http://127.0.0.1:8000) so the
   first Knowledge Map load during the demo is fast.

Run from the backend folder (takes ~2 minutes):
    venv\\Scripts\\python -m scripts.prepare_demo            # shows what would be erased
    venv\\Scripts\\python -m scripts.prepare_demo --yes      # do it
    venv\\Scripts\\python -m scripts.prepare_demo --yes --warm http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import sys
import time
import urllib.request

from sqlalchemy import func, select

from app.agents.answerer import Answerer
from app.config import ConfigError, get_settings
from app.db.database import DEMO_ORG_NAME, DEMO_TEAM_NAME, SessionLocal, init_db, seed_demo_data
from app.db.models import Conflict, InterviewSession, InterviewTurn, KnowledgeGap
from app.llm.openai_client import OpenAIClient
from app.memory.client import MemoryStore
from scripts.check_connections import check_hindsight, check_llm

logging.disable(logging.WARNING)
CONSOLIDATION_WAIT = 15  # seconds for Hindsight to finish background processing


def live_data_summary() -> list[str]:
    """Human-readable list of live data that a reset would erase."""
    init_db()
    with SessionLocal() as db:
        team = seed_demo_data(db)
        live_sessions = db.scalars(select(InterviewSession).where(
            InterviewSession.team_id == team.id, InterviewSession.session_number > 1)).all()
        answered = db.scalar(select(func.count(InterviewTurn.id)).where(
            InterviewTurn.session_id.in_([s.id for s in live_sessions]), InterviewTurn.answer.is_not(None))) or 0
        gaps = db.scalar(select(func.count(KnowledgeGap.id)).where(KnowledgeGap.team_id == team.id)) or 0
        conflicts = db.scalar(select(func.count(Conflict.id)).where(Conflict.team_id == team.id)) or 0
    with MemoryStore() as store:
        facts = store.list_facts()
    added = sum(1 for m in facts if m.metadata.get("person") and not m.metadata.get("session"))
    untracked = sum(1 for m in facts if not m.metadata.get("person"))

    lines = []
    if live_sessions:
        numbers = ", ".join(str(s.session_number) for s in live_sessions)
        lines.append(f"{len(live_sessions)} live interview session(s) ({numbers}) with {answered} answer(s)")
    if gaps:
        lines.append(f"{gaps} knowledge gap(s) logged from questions")
    if conflicts:
        lines.append(f"{conflicts} logged conflict(s)")
    if added:
        lines.append(f"{added} fact(s) added later by team members")
    if untracked:
        lines.append(f"{untracked} fact(s) with no source (added outside RelayMind, e.g. the Hindsight website)")
    return lines


def smoke_test() -> bool:
    """Ask the three demo questions against the freshly seeded memory."""
    ok = True
    with MemoryStore() as store:
        answerer = Answerer(OpenAIClient(), store, DEMO_TEAM_NAME, DEMO_ORG_NAME)
        checks = [
            ("My VPN keeps disconnecting every few minutes. How do I fix it?",
             lambda r: r.known and "1400" in r.answer and any(s.person == "Ravi" for s in r.sources)),
            ("Both internet lines are down. Who do I call?",
             lambda r: r.known and "Deepak" in r.answer),
            ("A new employee needs a Microsoft Teams phone number. How do I set that up?",
             lambda r: not r.known and r.log_gap),
        ]
        for question, passes in checks:
            result = answerer.answer(question)
            good = passes(result)
            ok &= good
            print(f"   {'✅' if good else '❌'} {question}\n      → {result.answer[:150]}")
    return ok


def warm(url: str) -> None:
    """Call the slow first-load endpoints once (logged in as the demo admin)."""
    base = url.rstrip("/")
    headers = {}
    try:
        req = urllib.request.Request(base + "/auth/demo-login", data=json.dumps({"role": "admin"}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            headers = {"Authorization": "Bearer " + json.loads(resp.read())["access_token"]}
    except Exception as exc:
        print(f"   ⚠️  demo login failed: {exc}")
    for path in ("/health", "/knowledge/map"):
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(urllib.request.Request(base + path, headers=headers), timeout=60) as resp:
                print(f"   ✅ {path} {resp.status} ({time.perf_counter() - t0:.1f}s)")
        except Exception as exc:
            print(f"   ⚠️  {path}: {exc} (is the backend running?)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Get RelayMind demo-ready")
    parser.add_argument("--yes", action="store_true", help="erase live data and reset without asking")
    parser.add_argument("--warm", metavar="URL", help="backend URL to warm up afterwards")
    args = parser.parse_args()

    try:
        settings = get_settings()
    except ConfigError as exc:
        print(f"❌ {exc}")
        return 1
    print(f"Bank '{settings.hindsight_bank_id}' · database {settings.database_url.split('@')[-1]}\n")

    print("1) Connections")
    if not (check_llm() and check_hindsight()):
        return 1

    print("\n2) Live data that the reset would erase")
    erased = live_data_summary()
    for line in erased or ["(nothing: already clean)"]:
        print(f"   • {line}")
    if erased and not args.yes:
        print("\nNothing changed. Re-run with --yes to erase this and reset the demo.")
        return 2

    print("\n3) Resetting memory and reloading Ravi's first interview (~20 s)")
    seed = subprocess.run([sys.executable, "-m", "scripts.seed_memory", "--reset"],
                          env=os.environ.copy(), capture_output=True, text=True, encoding="utf-8")
    print("   " + (seed.stdout.strip().splitlines() or ["(no output)"])[-1])
    if seed.returncode != 0:
        print(seed.stdout[-1500:], seed.stderr[-1500:])
        return 1

    print(f"\n4) Smoke test (waiting {CONSOLIDATION_WAIT}s for Hindsight to finish processing)")
    time.sleep(CONSOLIDATION_WAIT)
    if not smoke_test():
        print("\n❌ Smoke test failed. Re-run in a minute (Hindsight may still be processing).")
        return 1

    if args.warm:
        print("\n5) Warming the backend")
        warm(args.warm)

    print("\n🎉 Demo ready. Next live interview with Ravi will be session 2.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
