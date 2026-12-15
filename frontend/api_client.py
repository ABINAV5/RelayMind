"""
RelayMind — Backend API client. THE ONLY FILE THAT TALKS TO THE BACKEND.

WHAT TO BUILD
-------------
A small module of plain functions wrapping HTTP calls to the FastAPI backend
(BACKEND_URL from the root .env). Pages import these functions; they never
use `requests` directly.

GENERAL RULES
- Use requests with a timeout (e.g. 60s — LLM + memory calls can be slow).
- On connection error / non-2xx: raise a custom `BackendError(message)` with a
  human-readable message. Pages catch it and show st.error(...).
- MOCK MODE: if env var FRONTEND_MOCK=1, return realistic fake data instead of
  calling the backend, so the UI can be built before the backend is ready.
  Use the demo story: Suresh, Anjali, vendor "Lakshmi Chemicals", wrong HSN
  code, mentioned in session 4.

API CONTRACT (backend will implement exactly these — JSON in/out)
-----------------------------------------------------------------
health() -> GET /health                                  ✅ LIVE
    returns {"status": "ok" | "degraded", "memory_bank": "accounts-team",
             "llm": "ok" | "error", "memory": "ok" | "error",
             "database": "ok" | "error",
             "errors": {"<service>": "<message>"}}   # empty when all ok

start_interview(expert: str) -> POST /interview/start   body {"expert": "Suresh"}   ✅ LIVE
    returns {"session_id": str, "session_number": int,
             "question": str,                 # first question from the agent
             "covered_topics": [str], "gap_topics": [str],
             "open_gaps": [str],              # Anjali's unanswered questions to cover
             "resumed": bool}                 # true = unfinished session continued

send_answer(session_id: str, answer: str) -> POST /interview/answer   ✅ LIVE
    body {"session_id": ..., "answer": ...}
    returns {"next_question": str,
             "stored_facts": [str],           # facts extracted & saved to memory
             "contradictions": [ {"old": str, "new": str, "old_source": str} ],
             "gap_topics": [str],
             "resolved_gaps": [str]}          # open questions this answer just answered
    errors: 404 unknown session, 409 session already ended, 503 AI/memory down

end_interview(session_id: str) -> POST /interview/end   ✅ LIVE
    returns {"session_number": int, "facts_stored": int, "summary": str}

ask(question: str, use_memory: bool, asked_by: str = "Anjali") -> POST /ask   ✅ LIVE
    body {"question": ..., "use_memory": true/false, "asked_by": ...}
    returns {"answer": str,
             "use_memory": bool,
             "known": bool,                   # false => "I don't know", logged as a gap
             "confidence": "high" | "medium" | "low",
             "sources": [ {"person": "Suresh", "session": 4,
                           "date": "2026-11-20", "excerpt": str} ]}
    errors: 503 {"detail": "<friendly message>"} (AI/memory down), 422 (empty question)

add_fact(text: str, added_by: str = "Anjali") -> POST /facts   ✅ LIVE
    body {"text": ..., "added_by": ...}
    returns {"stored": bool,
             "message": str,                  # show to the user (why not saved, or "Saved…")
             "fact": str | None, "topic": str | None, "entity": str | None,
             "conflicts": [ {"old": str, "old_source": str, "resolution": str} ]}
    errors: 404 unknown added_by, 422 text too short, 503 AI/memory down

get_knowledge_map() -> GET /knowledge/map
    returns {"total_facts": int, "sessions": int,
             "topics": [ {"topic": str, "fact_count": int, "entities": [str]} ],
             "entities": [ {"name": str, "type": "vendor|system|person|process",
                            "fact_count": int} ],
             "gaps": [ {"question": str, "asked_by": str, "date": str} ]}

If the contract needs changing, agree it with the backend team first and
update this docstring.
"""
