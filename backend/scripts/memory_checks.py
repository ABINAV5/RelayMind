"""Phase 1 — extended memory checks (uses a throw-away test bank).

Verifies the Hindsight behaviours the agents will rely on:
  A. Tag filtering (only facts about one vendor)
  B. Metadata comes back on every result (for source citations)
  C. Unrelated question -> what scores look like (sets the "I don't know" threshold)
  D. Newer fact vs older fact (Grow / conflict behaviour)
  E. reflect() works
  F. Timings for store / recall / reflect

Run from the backend folder:
    venv\\Scripts\\python -m scripts.memory_checks
"""

from __future__ import annotations

import logging
import time
from dataclasses import replace

from app.config import get_settings
from app.memory.client import FactSource, Memory, MemoryStore

logging.disable(logging.WARNING)
TEST_BANK = "relaymind-phase1-checks"

FACTS = [
    ("Lakshmi Chemicals always writes HSN 2915 on invoices; the correct code is 2905. "
     "I fix it before uploading to the GST portal or the invoice is rejected.",
     FactSource("Suresh", 4, "2026-11-20", "gst-hsn", "Lakshmi Chemicals")),
    ("Billing contact at Lakshmi Chemicals is Kiran, extension 118.",
     FactSource("Suresh", 2, "2026-11-06", "contacts", "Lakshmi Chemicals")),
    ("Reddy Logistics always sends invoices late, usually after the 25th, "
     "so their payment goes into the next month's payment run.",
     FactSource("Suresh", 3, "2026-11-13", "payment-runs", "Reddy Logistics")),
]


def show(memories: list[Memory]) -> None:
    for m in memories:
        print(f"     [sem {m.semantic or 0:.2f}] {m.text[:100]}  📎 {m.source_label}")
    if not memories:
        print("     (no results)")


def timed(label: str, fn):
    t0 = time.perf_counter()
    result = fn()
    print(f"   ⏱  {label}: {time.perf_counter() - t0:.1f}s")
    return result


def main() -> int:
    store = MemoryStore(replace(get_settings(), hindsight_bank_id=TEST_BANK))
    try:
        store.ensure_bank()
        print("Storing 3 facts ...")
        for text, src in FACTS:
            timed(f"store ({src.entity}, session {src.session})",
                  lambda t=text, s=src: store.store_fact(t, s, context=f"AP handover interview, session {s.session}"))

        print("\nA. Tag filter: entity:lakshmi chemicals, query 'payment problems'")
        res = timed("recall", lambda: store.recall("payment problems", tags=["entity:lakshmi chemicals"]))
        show(res)
        a_ok = res and all("entity:lakshmi chemicals" in m.tags for m in res)
        print("   ✅ only Lakshmi facts" if a_ok else "   ❌ tag filter leaked other facts")

        print("\nB. Metadata on results")
        b_ok = bool(res) and all(m.metadata.get("person") and m.metadata.get("session") for m in res)
        print("   ✅ person + session present on every result" if b_ok else "   ❌ metadata missing")

        print("\nC. Unrelated question: 'What is the company's maternity leave policy?'")
        show(timed("recall", lambda: store.recall("What is the company's maternity leave policy?")))
        print("\n   Related question for comparison: 'When does Reddy Logistics get paid?'")
        show(store.recall("When does Reddy Logistics get paid?"))

        print("\nD. Newer fact from Anjali: contact changed to Ravi")
        timed("store", lambda: store.store_fact(
            "Lakshmi Chemicals' new billing contact is Ravi, extension 214. Kiran has left the company.",
            FactSource("Anjali", None, "2027-01-10", "contacts", "Lakshmi Chemicals"),
            context="Update added by successor"))
        show(store.recall("Who is the billing contact at Lakshmi Chemicals?"))

        print("\nE. reflect: 'What should a new AP executive know about Lakshmi Chemicals?'")
        text = timed("reflect", lambda: store.reflect(
            "What should a new AP executive know about Lakshmi Chemicals?"))
        print("     " + text.replace("\n", "\n     ")[:900])

        print("\nDone.")
        return 0
    finally:
        store.delete_bank()
        store.close()
        print(f"🧹 Deleted test bank '{TEST_BANK}'")


if __name__ == "__main__":
    raise SystemExit(main())
