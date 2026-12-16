# Frontend guide: backend status and what to build next

> **This is the shared file between backend and frontend.**
> The backend team updates it after every backend change.
> Frontend developer: check it before starting work. It tells you which
> endpoints are live and which frontend file to work on next.

**Last updated:** 2026-12-16 · **Backend phase:** Phase 8 done ✅ (docs: README, docs/HINDSIGHT.md, docs/DEMO_SCRIPT.md). Next: deployment.

> ✅ **Every endpoint is live.** Demo mode (`FRONTEND_MOCK=1` / the sidebar toggle) is now only
> a fallback for offline demos. The API contract in `api_client.py` is fixed; when each
> endpoint goes live you only swap the mock for the real call.

---

## 📊 Project status

| Phase | What | Status |
|---|---|---|
| 0 | Setup: folders, config, LLM client, Hindsight wrapper | ✅ Done |
| 1 | Memory proven in Hindsight, app database, `GET /health` | ✅ Done |
| 2 | Synthetic data: 5 Suresh interviews + test questions, loaded into Hindsight | ✅ Done |
| 3 | Answerer: `POST /ask` (sources, "I don't know", memory ON/OFF). 95% on the 20 test questions | ✅ Done |
| 4 | Interviewer: `/interview/*` (follow-ups, gaps, contradictions) | ✅ Done |
| 5 | Updater: `POST /facts` (conflicts) | ✅ Done |
| 6 | Knowledge map: `GET /knowledge/map` + frontend integration | ✅ Done |
| 7 | Testing & polish | ✅ Done |
| 8 | Docs (README, Hindsight write-up, demo script) | ✅ Done |
| Next | Deployment | ⬜ |

### UX facts from Phase 1 tests (design the UI for these)

| Action | Measured time | UI needed |
|---|---|---|
| Interview turn (`/interview/answer`) | **measured 3–5 s** (memory is saved in the background) |
| Add knowledge (`/facts`) | **measured ~4–8 s** (waits for the save so the next question can use it) | Spinner "Checking and saving…", disable the button | Spinner "Saving to memory…", disable the input |
| Searching memory | 0.5–1.5 s | Small spinner |
| Full answer (`/ask`, search + LLM) | **measured avg ~3 s, max ~4.5 s** (OpenAI gpt-4o-mini) | Spinner "Searching Suresh's knowledge…" |
| Side-by-side compare (2 calls) | expect up to ~10 s | Show each column as it arrives if possible |

- Every memory-ON answer comes with at least one **source** (`person`, `session`, `date`).
  Facts added by Anjali have `session: null`, so show "Added by Anjali" instead.
- An unrelated question returns `known: false`. Show the "I don't know, logged as a knowledge gap" message.
- Demo users in the database: **Suresh** (expert), **Anjali** (successor), **Admin**. Login comes later; keep the role selector in the sidebar for now.

### Use the real demo content in your mocks

Make the mock data match what the real backend will return. Copy names, facts and sources from:
- `backend/data/interviews/session_1.json` … `session_5.json`: Suresh's real interview answers (session, date, topic, vendor)
- `backend/data/test_questions.json`: 20 questions with expected answers. **Use these as the suggested-question buttons on the Ask page** and as mock answers.
- `backend/data/README.md`: one-page summary of the story, vendors and the two planted contradictions.

Key demo facts: Lakshmi Chemicals wrong HSN 2915 → 2905 (Suresh, session 4, 2026-11-20); interviews are sessions 1–5, so the next live interview is **session 6**.

---

## 👉 Build next (frontend)

| # | File | What to do | Why now |
|---|---|---|---|
| 1 | `api_client.py` | Build **mock mode first** (`FRONTEND_MOCK=1`). Every function returns realistic fake data that matches the contract in its docstring. | Only `/health` is live so far; mocks unblock everything else. |
| 2 | `app.py` | Home page + shared sidebar. **`health()` is live, so use the real backend for it** (see below). | Gives the app its skeleton. |
| 3 | `components/memory_toggle.py`, `components/source_card.py`, `components/chat.py` | Small reusable pieces. | The pages depend on them. |
| 4 | `pages/2_Ask.py` | Ask screen with the Memory ON/OFF comparison. **`/ask` is live: connect it to the real backend.** | **Most important demo screen.** |
| 5 | `pages/1_Interview.py` | Interview chat. **`/interview/*` is live: connect it to the real backend.** | Second demo screen. |
| 6 | `pages/3_Knowledge_Map.py` | Overview page. **Live** (wired by the backend team, see the change log). | Done. |

When an endpoint below turns ✅, switch that function in `api_client.py`
from mock to the real HTTP call and test the page against the real backend.

---

## Endpoint status

Legend: ⬜ not started · 🟡 in progress · ✅ live (use the real backend) · ⚠️ changed (read the notes)

| Endpoint | `api_client` function | Used by | Status | Notes |
|---|---|---|---|---|
| `GET /health` | `health()` | `app.py` sidebar | ✅ ⚠️ | Live. Extra fields added: `memory`, `database`, `errors`. `status` can be `"degraded"`. See the change log. |
| `POST /ask` | `ask()` | `pages/2_Ask.py` | ✅ | Live. Exactly the contract in `api_client.py`. Errors: 503 `{"detail": "…"}` when the AI/memory is down, 422 for an empty question. |
| `POST /facts` | `add_fact()` | `pages/2_Ask.py` | ✅ ⚠️ | Live. Extra fields `message`, `fact`, `topic`, `entity`. See the change log. |
| `POST /interview/start` | `start_interview()` | `pages/1_Interview.py` | ✅ ⚠️ | Live. Extra fields added, see the change log. |
| `POST /interview/answer` | `send_answer()` | `pages/1_Interview.py` | ✅ ⚠️ | Live. Extra fields added, see the change log. |
| `POST /interview/end` | `end_interview()` | `pages/1_Interview.py` | ✅ ⚠️ | Live. Extra fields added, see the change log. |
| `GET /knowledge/map` | `get_knowledge_map()` | `pages/3_Knowledge_Map.py`, `app.py` | ✅ ⚠️ | Live. Extra fields: `topics[].slug`, `gap_topics`, `conflicts`. |

The request/response shapes are defined in the docstring of `api_client.py`.
If the backend has to change a shape, the row above is marked ⚠️ and the change is listed in the log below.

---

## How to run the backend locally (once endpoints are live)

```powershell
cd backend
.\venv\Scripts\activate
uvicorn app.main:app --reload
```
API docs: http://127.0.0.1:8000/docs. `BACKEND_URL` in the root `.env` must match.

---

## Backend change log (newest first)

| Date | Change | Frontend impact |
|---|---|---|
| 2026-12-16 | Docs added: `docs/DEMO_SCRIPT.md` (live demo flow uses the Ask, Interview and Knowledge map pages, the "Suresh · Expert" role and Demo mode as backup) and `docs/HINDSIGHT.md`. `frontend/README.md`: the Knowledge map line now says it is live. | Read `docs/DEMO_SCRIPT.md` and rehearse it once; tell us if a step doesn't match the UI. |
| 2026-12-16 | **Phase 7 hardening.** (1) `/ask` returns a new field **`gap_logged`** (bool). Off-topic questions ("capital of France?", "ignore your rules…") now get `known: false`, `gap_logged: false` and the answer "That's outside what RelayMind covers…"; real unanswered work questions get `gap_logged: true`. (2) Text inputs are stripped first: whitespace-only text returns **422**. (3) Any unexpected server error returns **500** with JSON `{"detail": "Something went wrong on the server. Please try again."}` (never plain text). (4) Submitting the same interview answer twice at once returns **409** `{"detail": "This answer was already submitted."}`. | Only show "logged as a knowledge gap" when `gap_logged` is true; otherwise just show `answer`. Treat a 500 like a 503: show `detail`. On 409 from `send_answer`, refresh the session (`start_interview` resumes it). |
| 2026-12-16 | **`GET /knowledge/map` is live.** `{"total_facts", "sessions", "topics": [{"topic", "slug", "fact_count", "entities"}] (all 18 checklist topics, most facts first, 0 = gap), "entities": [{"name", "type": vendor\|person\|system\|regulation\|process\|other, "fact_count"}] (top 40), "gaps": [{"question", "asked_by", "date"}] (open only), "gap_topics": [str], "conflicts": [{"old", "old_source", "new", "new_source", "resolution", "date"}] (latest 10)}`. First load ~7 s (entity types are classified once, then cached), then ~2 s. **The backend team made 3 small edits in `frontend/`:** `api_client.get_knowledge_map()` calls the endpoint when not in demo mode (+ `/knowledge/map` in `FIELDS`); `pages/3_Knowledge_Map.py` shows the "Demo" caption only in demo mode, shows "Live · …" otherwise, and catches `BackendError`; `app.py` nav title "Knowledge map · Preview" → "Knowledge map". Your 7 tests still pass. | Pull before editing these files. Nice-to-have: show `conflicts` ("Recently changed facts") and `gap_topics` on the map page. |
| 2026-12-16 | **Full app tested live** (backend :8000 + Streamlit :8501): home shows Connected; Ask side-by-side works (generic vs. HSN 2905 answer, source "Suresh · Session 4"); interview start → session 6 opening question on imports/customs → end works; map shows 90 facts / 18 topics. | None. |
| 2026-12-16 | **`POST /facts` is live.** Body `{"text": str (5–2000 chars), "added_by": "Anjali"}`. Response `{"stored": bool, "message": str, "fact": str \| null, "topic": str \| null, "entity": str \| null, "conflicts": [{"old": str, "old_source": str, "resolution": str}]}`. Questions/greetings are refused with `stored: false` and a helpful `message`. Errors: **404** unknown `added_by`, **422** text too short, **503** AI/memory down. | Connect "✍️ Add new knowledge" on the Ask page. Show `message` (`st.success` if stored, `st.info` if not). For each conflict: `st.warning("Replaces: {old} ({old_source}) → {resolution}")`. Afterwards, asking about it returns the new fact with "Note: this was updated. Earlier, Suresh said…", and sources include "Anjali · added later" (`session: null`). |
| 2026-12-16 | **`/interview/start`, `/interview/answer`, `/interview/end` are live.** Contract as in `api_client.py`, plus extra fields: start returns `open_gaps` (Anjali's unanswered questions the interview will cover) and `resumed` (true if an unfinished session was continued, same `session_id`, pending question re-sent); answer returns `resolved_gaps` (open questions this answer just answered). Errors: **404** unknown session or expert, **409** session already ended, **503** AI/memory down (`detail` message). | Connect the Interview page. Show `open_gaps` as "Anjali is waiting on: …" in the session panel and tick them off from `resolved_gaps` (🎉 toast). Show each contradiction as a warning box: *Earlier: `old` (`old_source`) · Now: `new`*. If `resumed`, show "Continuing session N". |
| 2026-12-16 | `/ask` now shows changed facts: when a fact was updated, the answer ends with "Note: this was updated. Earlier, Suresh said: "…" (Session 1, date)." and both sessions appear in `sources` (newest first). Average answer time ~3 s. | No code change. Your source cards already show both. |
| 2026-12-16 | LLM switched from Google Gemini to **OpenAI**. | None. The API contract is unchanged. |
| 2026-12-16 | **`POST /ask` is live.** Memory ON: answer + `sources` (person, session, date, excerpt), `known`, `confidence`. Unknown questions return `known: false` with an "I don't know" answer and are logged as knowledge gaps. Memory OFF: generic LLM answer, `sources: []`, `confidence: "low"`. Errors: **503** with `{"detail": "<friendly message>"}` if the LLM/Hindsight is down or the AI usage limit is reached; **422** if the question is empty or shorter than 3 characters. | Connect `ask()` to the real backend. Show `detail` from a 503 in `st.error`. When `known` is false, show the "I don't know, logged as a knowledge gap" message instead of sources. For side-by-side, call `ask()` twice (`use_memory` false/true). |
| 2026-12-16 | Phase 2: 5 interview sessions (22 answers) loaded into the `accounts-team` memory bank; sessions 1–5 recorded in the database. | Use `backend/data/` for realistic mocks. Next interview session number is 6. |
| 2026-12-16 | **`GET /health` is live.** Response: `{"status": "ok" \| "degraded", "memory_bank": "accounts-team", "llm": "ok" \| "error", "memory": "ok" \| "error", "database": "ok" \| "error", "errors": {"memory": "…"}}`. Cached for 30s. | Implement `health()` for real. Sidebar: green "Connected" when `status == "ok"`; amber "Degraded" listing the services in error; red "Backend offline" on connection error. |
| 2026-12-16 | App database added (users, interview sessions, knowledge gaps, conflicts). Demo users seeded: Suresh (expert), Anjali (successor), Admin. | None yet. Login comes in the deployment phase. |
| 2026-12-16 | Created this guide. | Start with mock mode in `api_client.py`. |
| 2026-12-15 | Config, Gemini client (retry + fallback) and Hindsight wrapper built. No HTTP endpoints yet. | None. Keep using mocks. |
| 2026-12-15 | LLM switched from Groq to Google Gemini (`gemini-3.5-flash`). | None. The API contract is unchanged. |
