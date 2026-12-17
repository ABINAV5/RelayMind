"""Evaluate RelayMind against data/test_questions.json.

Mode ``recall`` (Phase 2): checks Hindsight retrieval only, without the LLM.
  For each answerable question: are the expected terms in the recalled facts,
  and is the expected source session among them?
  For "unknown" questions: how close is the best match? The gap between the
  two groups' semantic scores tells the Answerer where "I don't know" starts.

Mode ``answer`` (Phase 3): runs the full Answerer (recall + OpenAI) end to end.
  Answerable questions must be answered (known), contain the expected terms
  and cite the expected session. Unknown questions must get "I don't know".

Run from the backend folder:
    venv\\Scripts\\python -m scripts.evaluate --mode recall
    venv\\Scripts\\python -m scripts.evaluate --mode answer

The questions are about the Accounts Payable dataset (data/interviews). Load it into its own
bank first, so the demo organisation isn't touched:
    venv\\Scripts\\python -m scripts.seed_memory --dataset pharma --bank eval-pharma --reset
    venv\\Scripts\\python -m scripts.evaluate --mode answer --bank eval-pharma
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path

from app.agents.answerer import Answerer
from app.llm.openai_client import LLMError, OpenAIClient
from app.memory.client import Memory, MemoryStore

logging.disable(logging.WARNING)
QUESTIONS_FILE = Path(__file__).resolve().parents[1] / "data" / "test_questions.json"


def evaluate_recall(top_k: int, bank: str | None = None) -> int:
    data = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    questions = data["questions"]
    answerable_best: list[float] = []
    unknown_best: list[float] = []
    passed = 0

    print(f"{'ID':<4} {'Category':<13} {'Terms':<6} {'Source':<7} {'Best sem':<8} Question")
    print("-" * 100)
    with MemoryStore(bank_id=bank) as store:
        for q in questions:
            memories: list[Memory] = store.recall(q["question"])[:top_k]
            best = max((m.semantic or 0.0 for m in memories), default=0.0)
            text = " ".join(m.text for m in memories).lower()
            sessions = {m.metadata.get("session") for m in memories}

            if q["category"] == "unknown":
                unknown_best.append(best)
                terms_ok = source_ok = True
                mark = "n/a"
                src_mark = "n/a"
            else:
                answerable_best.append(best)
                terms_ok = all(t.lower() in text for t in q["must_mention"])
                source_ok = str(q["source_sessions"][0]) in sessions
                mark = "✅" if terms_ok else "❌"
                src_mark = "✅" if source_ok else "❌"
            ok = terms_ok and source_ok
            passed += ok
            print(f"{q['id']:<4} {q['category']:<13} {mark:<6} {src_mark:<7} {best:<8.2f} {q['question'][:60]}")
            if not ok:
                for m in memories[:3]:
                    print(f"       ↳ [{m.semantic or 0:.2f}] {m.text[:85]}  📎 {m.source_label}")

    n_ans = len(answerable_best)
    print("-" * 100)
    print(f"Retrieval: {passed - len(unknown_best)}/{n_ans} answerable questions passed (top {top_k} memories).")
    if answerable_best and unknown_best:
        lo, hi = min(answerable_best), max(unknown_best)
        print(f"Semantic score: answerable min {lo:.2f} (avg {sum(answerable_best)/n_ans:.2f}) "
              f"vs unknown max {hi:.2f}.")
        if lo > hi:
            print(f"➡  Clean separation: a threshold around {(lo + hi) / 2:.2f} splits them.")
        else:
            print("➡  Overlap: a score threshold alone can't decide 'I don't know'; "
                  "the Answerer must also ask the LLM whether the facts answer the question.")
    return 0 if passed == len(questions) else 1


def evaluate_answers(delay: float, bank: str | None = None) -> int:
    """Run every test question through the Answerer and score the result."""
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))["questions"]
    passed, times = 0, []
    print(f"{'ID':<4} {'Category':<13} {'Known':<6} {'Terms':<6} {'Cited':<6} {'Secs':<5} Answer")
    print("-" * 110)
    with MemoryStore(bank_id=bank) as store:
        answerer = Answerer(OpenAIClient(), store, "Accounts Payable", "Deccan Pharma Ltd, Hyderabad")  # dataset's org
        for q in questions:
            t0 = time.perf_counter()
            try:
                r = answerer.answer(q["question"])
            except LLMError as exc:
                print(f"{q['id']:<4} ERROR {exc}")
                continue
            secs = time.perf_counter() - t0
            times.append(secs)
            cited = {s.session for s in r.sources}
            if q["category"] == "unknown":
                ok = not r.known
                marks = ("✅" if ok else "❌", "n/a", "n/a")
            else:
                known_ok = r.known
                terms_ok = all(t.lower() in r.answer.lower() for t in q["must_mention"])
                cited_ok = any(s in cited for s in q["source_sessions"])
                ok = known_ok and terms_ok and cited_ok
                marks = tuple("✅" if x else "❌" for x in (known_ok, terms_ok, cited_ok))
            passed += ok
            print(f"{q['id']:<4} {q['category']:<13} {marks[0]:<6} {marks[1]:<6} {marks[2]:<6} "
                  f"{secs:<5.1f} {r.answer[:70]}")
            if not ok or q["category"] == "contradiction":
                print(f"       Q: {q['question']}\n       A: {r.answer}")
                for s in r.sources:
                    print(f"       📎 {s.person} · Session {s.session} · {s.date}: {s.excerpt[:70]}")
            time.sleep(delay)
    print("-" * 110)
    avg = sum(times) / len(times) if times else 0
    print(f"Answer accuracy: {passed}/{len(questions)} ({100 * passed / len(questions):.0f}%). "
          f"Average time {avg:.1f}s, slowest {max(times, default=0):.1f}s.")
    return 0 if passed == len(questions) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate RelayMind on the test questions")
    parser.add_argument("--mode", choices=["recall", "answer"], default="recall")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--delay", type=float, default=1.0, help="seconds between questions (rate limits)")
    parser.add_argument("--bank", default="eval-pharma", help="bank holding the pharma dataset")
    args = parser.parse_args()
    if args.mode == "answer":
        return evaluate_answers(args.delay, args.bank)
    return evaluate_recall(args.top_k, args.bank)


if __name__ == "__main__":
    raise SystemExit(main())
