"""Evaluate RelayMind against data/test_questions.json.

Mode ``recall`` (Phase 2): checks Hindsight retrieval only, without the LLM.
  For each answerable question: are the expected terms in the recalled facts,
  and is the expected source session among them?
  For "unknown" questions: how close is the best match? The gap between the
  two groups' semantic scores tells the Answerer where "I don't know" starts.

Mode ``answer`` is added in Phase 3 (full Answerer, end to end).

Run from the backend folder:
    venv\\Scripts\\python -m scripts.evaluate --mode recall
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from app.memory.client import Memory, MemoryStore

logging.disable(logging.WARNING)
QUESTIONS_FILE = Path(__file__).resolve().parents[1] / "data" / "test_questions.json"


def evaluate_recall(top_k: int) -> int:
    data = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    questions = data["questions"]
    answerable_best: list[float] = []
    unknown_best: list[float] = []
    passed = 0

    print(f"{'ID':<4} {'Category':<13} {'Terms':<6} {'Source':<7} {'Best sem':<8} Question")
    print("-" * 100)
    with MemoryStore() as store:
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate RelayMind on the test questions")
    parser.add_argument("--mode", choices=["recall"], default="recall")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()
    return evaluate_recall(args.top_k)


if __name__ == "__main__":
    raise SystemExit(main())
