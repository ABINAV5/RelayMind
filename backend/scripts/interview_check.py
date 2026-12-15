"""Phase 4 — live Interviewer check on a THROW-AWAY memory bank.

Runs a short scripted interview against real OpenAI + Hindsight, without
touching the demo bank: the opening question should target the successor's
open question (customs duty), the first answer should resolve it, and the
"Thursday" answer should be flagged as contradicting session 1 ("Friday").

Run from the backend folder:
    venv\\Scripts\\python -m scripts.interview_check
"""

from __future__ import annotations

import logging
import time

from app.agents.interviewer import InterviewContext, Interviewer
from app.agents.topics import topic_coverage
from app.llm.openai_client import OpenAIClient
from app.memory.client import FactSource, MemoryStore

logging.disable(logging.WARNING)
TEST_BANK = "relaymind-interview-check"

SEED = [
    ("Interviewer: How often do payments go out?\nSuresh: Payment run is every Friday; "
     "upload to the HDFC portal before 2 PM.",
     FactSource("Suresh", 1, "2026-11-03", "payments", "HDFC corporate banking portal")),
    ("Interviewer: Any GST issues with vendors?\nSuresh: Lakshmi Chemicals always writes HSN 2915; "
     "the correct code is 2905.",
     FactSource("Suresh", 4, "2026-11-20", "gst-hsn", "Lakshmi Chemicals")),
]
ANSWERS = [
    "For imports we pay customs duty online on ICEGATE through the HDFC account, before the bill of "
    "entry is cleared. Our customs agent is Mehta Clearing in Shamshabad; Rakesh there sends the challan.",
    "Actually, payment runs happen every Thursday now, not Friday.",
    "Sorry, Friday is correct. Thursday is only when Friday is a bank holiday.",
]


def main() -> int:
    store = MemoryStore(bank_id=TEST_BANK)
    try:
        store.ensure_bank()
        for content, source in SEED:
            store.store_fact(content, source)
        interviewer = Interviewer(OpenAIClient(), store)
        ctx = InterviewContext(
            expert="Suresh", expert_title="Senior AP Executive (12 yrs, retiring)",
            organization="Deccan Pharma Ltd, Hyderabad", team="Accounts Payable", session_number=6,
            coverage=topic_coverage(store.list_facts()),
            open_gaps=["How do I process import duty payments at customs?"],
        )
        t0 = time.perf_counter()
        question, topic = interviewer.opening_question(ctx, store.recall("Most important things Suresh explained")[:6])
        print(f"🎤 ({time.perf_counter() - t0:.1f}s, topic={topic}) {question}\n")

        for turn, answer in enumerate(ANSWERS, start=2):
            t0 = time.perf_counter()
            r = interviewer.process_answer(ctx, turn, question, answer)
            print(f"👤 Suresh: {answer}")
            for fact in r.stored_facts:
                print(f"   💾 {fact}")
            print(f"   🏷  topic={r.topic} entity={r.entity}"
                  + (f"  ✅ resolves: {[ctx.open_gaps[i] for i in r.resolved_gaps]}" if r.resolved_gaps else ""))
            for c in r.contradictions:
                print(f"   ⚠️  CONTRADICTION: earlier \"{c.old}\" [{c.old_source}] vs now \"{c.new}\"")
            print(f"🎤 ({time.perf_counter() - t0:.1f}s) {r.next_question}\n")
            ctx.history.append((question, answer))
            if r.resolved_gaps:
                ctx.open_gaps = [g for i, g in enumerate(ctx.open_gaps) if i not in r.resolved_gaps]
            question = r.next_question
            time.sleep(5)  # let Hindsight finish extracting the async-stored answer

        print("📝 Summary:\n" + interviewer.summarize(ctx))
        return 0
    finally:
        store.delete_bank()
        store.close()
        print(f"\n🧹 Deleted test bank '{TEST_BANK}'")


if __name__ == "__main__":
    raise SystemExit(main())
