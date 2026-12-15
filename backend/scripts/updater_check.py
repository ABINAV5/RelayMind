"""Phase 5 — live Updater ("Grow") check on a THROW-AWAY memory bank.

1. Seed Suresh's session-2 fact: Lakshmi Chemicals' billing contact is Kiran, ext. 118.
2. Anjali adds: the new contact is Ravi, ext. 214  -> stored, conflict with Kiran flagged.
3. Anjali sends a question instead of a fact      -> refused, nothing stored.
4. Anjali asks who the contact is                 -> Answerer says Ravi (Anjali) and notes Kiran (Suresh).

Run from the backend folder:
    venv\\Scripts\\python -m scripts.updater_check
"""

from __future__ import annotations

import logging
import time

from app.agents.answerer import Answerer
from app.agents.updater import Updater
from app.llm.openai_client import OpenAIClient
from app.memory.client import FactSource, MemoryStore

logging.disable(logging.WARNING)
TEST_BANK = "relaymind-updater-check"
TEAM, ORG = "Accounts Payable", "Deccan Pharma Ltd, Hyderabad"


def main() -> int:
    store = MemoryStore(bank_id=TEST_BANK)
    try:
        store.ensure_bank()
        store.store_fact(
            "Interviewer: Which vendor contacts should Anjali know?\nSuresh: For Lakshmi Chemicals the billing "
            "contact is Kiran, extension 118 on their main office line.",
            FactSource("Suresh", 2, "2026-11-06", "contacts", "Lakshmi Chemicals"),
        )
        llm = OpenAIClient()
        updater = Updater(llm, store, TEAM, ORG)

        for text in ["Lakshmi Chemicals has a new billing contact: Ravi, ext 214. Kiran left last month.",
                     "Who handles billing at Lakshmi now?"]:
            t0 = time.perf_counter()
            r = updater.add_fact(text, "Anjali")
            print(f"✍️  Anjali adds: {text}\n   ({time.perf_counter() - t0:.1f}s) stored={r.stored} | {r.message}")
            if r.fact:
                print(f"   💾 {r.fact}  [topic={r.topic}, entity={r.entity}]")
            for c in r.conflicts:
                print(f"   ⚠️  replaces: \"{c.old}\" [{c.old_source}]\n       → {c.resolution}")
            print()

        time.sleep(3)
        question = "Who is the billing contact at Lakshmi Chemicals?"
        t0 = time.perf_counter()
        a = Answerer(llm, store, TEAM, ORG).answer(question)
        print(f"❓ {question}\n💬 ({time.perf_counter() - t0:.1f}s) {a.answer}")
        for s in a.sources:
            print(f"   📎 {s.person}" + (f" · Session {s.session}" if s.session else " · added later")
                  + f" · {s.date}: {s.excerpt}")
        return 0
    finally:
        store.delete_bank()
        store.close()
        print(f"\n🧹 Deleted test bank '{TEST_BANK}'")


if __name__ == "__main__":
    raise SystemExit(main())
