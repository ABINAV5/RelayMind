"""Phase 1 — Memory proof.

Proves the core loop works end to end before anything else is built:

1. Check the OpenAI key/models respond.
2. Create a Hindsight memory bank (a throw-away test bank, so the demo bank stays clean).
3. Store ONE fact (the planted Lakshmi Chemicals HSN fact) with source metadata.
4. Recall it with a DIFFERENTLY-WORDED question and print the source.
5. Delete the test bank (pass --keep to keep it).

Run from the backend folder:
    venv\\Scripts\\python -m scripts.memory_proof
"""

from __future__ import annotations

import sys
import time
from dataclasses import replace

from app.config import ConfigError, get_settings
from app.llm.openai_client import LLMError, OpenAIClient
from app.memory.client import FactSource, MemoryError_, MemoryStore

TEST_BANK = "relaymind-phase1-proof"

FACT = (
    "Lakshmi Chemicals always puts the wrong HSN code on their invoices. "
    "They write 2915 but the correct code for the solvent they supply is 2905. "
    "I correct it manually in the invoice before uploading to the GST portal, "
    "otherwise the invoice gets rejected."
)
QUESTION = "Why does the invoice from Lakshmi Chemicals keep getting rejected?"


def main() -> int:
    keep = "--keep" in sys.argv
    try:
        settings = get_settings()
    except ConfigError as exc:
        print(f"❌ {exc}")
        return 1

    # 1. OpenAI
    print(f"1) Checking OpenAI ({settings.openai_primary_model}) ...")
    try:
        reply = OpenAIClient(settings).generate("Reply with exactly: OK")
        print(f"   ✅ OpenAI replied: {reply!r}")
    except LLMError as exc:
        print(f"   ❌ {exc}")
        return 1

    # 2. Bank
    store = MemoryStore(replace(settings, hindsight_bank_id=TEST_BANK))
    print(f"2) Creating test memory bank '{TEST_BANK}' at {settings.hindsight_url} ...")
    try:
        store.ensure_bank()
        print("   ✅ Bank ready")

        # 3. Store
        print("3) Storing one fact (Suresh, session 4) ...")
        t0 = time.perf_counter()
        store.store_fact(
            FACT,
            FactSource(person="Suresh", session=4, date="2026-11-20",
                       topic="gst-hsn", entity="Lakshmi Chemicals"),
            context="Accounts Payable handover interview, session 4",
        )
        print(f"   ✅ Stored in {time.perf_counter() - t0:.1f}s")

        # 4. Recall with different wording
        print(f"4) Recalling with a different question:\n   ❓ {QUESTION}")
        t0 = time.perf_counter()
        memories = store.recall(QUESTION)
        print(f"   Found {len(memories)} memories in {time.perf_counter() - t0:.1f}s")
        for m in memories:
            print(f"   🧠 {m.text}\n      📎 {m.source_label}  (type={m.type}, score={m.score})")

        ok = any("hsn" in m.text.lower() or "2905" in m.text for m in memories)
        print("\n✅ PHASE 1 PASSED — memory store + recall works." if ok
              else "\n❌ PHASE 1 FAILED — the HSN fact was not recalled.")
        return 0 if ok else 1
    except MemoryError_ as exc:
        print(f"   ❌ {exc}")
        return 1
    finally:
        if not keep:
            try:
                store.delete_bank()
                print(f"5) 🧹 Deleted test bank '{TEST_BANK}'")
            except MemoryError_ as exc:  # cleanup is best-effort
                print(f"5) (skipped cleanup: {exc})")
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
