# Frontend guide: backend status and what to build next

> **This is the shared file between backend and frontend.**
> The backend team updates it after every backend change.
> Frontend developer: check it before starting work. It tells you which
> endpoints are live and which frontend file to work on next.

**Last updated:** 2026-12-17 · **v2 complete ✅** — backend and frontend connected and tested end to end
(register → add members → forced password change → expert interview + share freely → successor cited
answer → one-click demo). `DEMO_ANONYMOUS` is now **false**: every call needs a login token.

---

## 🆕 v2: Organisations, login & roles (built ✅)

RelayMind is now multi-organisation. Each organisation registers, gets a **private memory bank**,
and has three roles. Nothing is hard-coded to Suresh / Lakshmi anymore — that's only the **demo
organisation** (Deccan Pharma), reached through the separate demo page.

| Role | Who | Can do |
|---|---|---|
| **admin** | creates and manages the organisation | register org, add/remove members, see knowledge map, ask |
| **expert** | senior person handing over knowledge | guided interview (own sessions only), "share freely" notes, ask, map |
| **successor** | new person taking over | ask (with suggestions), add updates, see map |

### 👉 Build order (each file contains its full spec as a comment)

| # | File (new) | What |
|---|---|---|
| 1 | `components/auth_session.py` | token in session_state, `Authorization` header on every call, 401/403 handling, **role-based navigation** in `app.py`, remove "Viewing as" selector |
| 2 | `pages/login.py` | email + password login |
| 3 | `pages/register.py` | register organisation + first admin, department picker (25 types) |
| 4 | `pages/setup_account.py` | invited members set their own password (no temporary passwords) |
| 5 | `pages/demo.py` | **separate** demo landing: one-click Admin / Suresh (expert) / Anjali (successor) |
| 6 | `components/mic_input.py` | 🎤 browser speech-to-text (free, Chrome/Edge), editable result |
| 7 | `pages/expert_home.py` | guided interview with **topic chooser** + **share freely** tab, both with mic |
| 8 | `pages/successor_home.py` | ask (mic) + **backend suggestions** + add update (mic) |
| 9 | `pages/admin_home.py`, `pages/admin_members.py` | org dashboard, invite members by email, reset, deactivate |

**Transition:** the backend's `.env` has `DEMO_ANONYMOUS=true`, so requests **without** a token still
work and act as demo users (your current pages keep working while you build). It must be `false` in
deployment. Once your pages send tokens, tell us and we switch it off.

### v2 contract

All errors are JSON `{"detail": "…"}`. Send `Authorization: Bearer <access_token>` on every call except
the public ones. **401** = not logged in / expired / deactivated → go to Login. **403** = wrong role.

**Login response** (`/auth/login`, `/auth/register` 201, `/auth/demo-login`):
```json
{"access_token": "eyJ…", "token_type": "bearer", "expires_in": 43200,
 "user": {"id": "…", "name": "Priya", "email": "priya@x.com", "role": "admin|expert|successor",
          "job_title": "IT lead", "must_change_password": false},
 "organization": {"id": "…", "name": "Northwind Tech", "description": "…", "is_demo": false},
 "department": {"slug": "it-support", "label": "IT Support & Helpdesk", "category": "Technology"}}
```

| Endpoint | Who | Body → Response |
|---|---|---|
| `GET /auth/departments` | public | → `[{slug, label, category, description, topics: [label]}]` (25) |
| `POST /auth/register` | public | `{organization_name, department, description?, admin_name, email, password}` → 201 login response · 409 email exists · 422 weak password/invalid email/unknown department |
| `POST /auth/login` | public | `{email, password}` → login response · 401 "Invalid email or password." · 429 too many attempts |
| `POST /auth/demo-login` | public | `{role: "admin"\|"expert"\|"successor"}` → login response for the **demo org** · 404 demo disabled |
| `GET /auth/me` | any | → login response without the token fields |
| `POST /auth/change-password` | any | `{current_password, new_password}` → 204 · 401 wrong current · 422 weak · 400 demo account |
| `GET /org` | admin | → `{id, name, description, is_demo, department, members: {admin, expert, successor}, interview_sessions}` |
| `PATCH /org` | admin | `{name?, description?}` → same as GET · 403 demo org |
| `GET /org/members` | admin | → `[{id, name, email, role, job_title, is_active, must_change_password, last_login_at}]` |
| `POST /org/members` | admin | `{name, email, role, job_title?}` → 201 `{member, message}` (member `status: "invited"`, **no password**) · 409 email used · 403 demo |
| `POST /auth/activate` | public | `{email, password}` → login response · 404 not invited · 409 already set up · 422 weak password · 429 too many attempts |
| `POST /org/members/{id}/reset-password` | admin | → `{member, message}`: clears the password; the member sets a new one via Set up account |
| `PATCH /org/members/{id}` | admin | `{role?, job_title?, is_active?}` → member · 400 can't deactivate/demote yourself · 404 not in your org |
| `GET /knowledge/topics` | any | → `{department, topics: [{slug, label, hint, fact_count}]}` (expert's topic chooser) |
| `GET /knowledge/suggestions?limit=6` | any | → `{department, suggestions: [{question, topic, slug, fact_count}], message}` |
| `POST /interview/start` | **expert** | `{topic?: slug}` → as before (`session_id, session_number, question, covered_topics, gap_topics, open_gaps, resumed`) · 422 unknown topic. Sending a new `topic` during a session replaces the waiting question |
| `POST /interview/answer`, `/end` | **expert** (own sessions only) | unchanged · 404 if not your session |
| `GET /interview/sessions` | **expert** | → `[{session_id, session_number, status, facts_stored, started_at, ended_at}]` |
| `POST /ask` | any | `{question, use_memory}` (**`asked_by` is ignored**: the logged-in user) → unchanged |
| `POST /facts` | any | `{text}` (5–**4000** chars, **`added_by` ignored**) → adds **`facts: [str]`** (all facts found in the note) |
| `GET /knowledge/map`, `GET /health` | any / public | unchanged (topics now follow the org's department) |

Password rules: at least 8 characters (any letters, numbers, spaces or symbols). Emails are case-insensitive.
Members have `status`: `invited` (no password yet) · `active` · `inactive`. Logging in before setup returns 401 with a hint to use Set up account. `must_change_password` is always false now.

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

## ✅ v1 build order (done, kept for reference)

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
| 2026-12-17 | **Fix: Ask button after voice input.** The mic wrote its text into the box without handing it to Streamlit, so after asking the box wasn't cleared and a second Ask (e.g. after switching *Use Hindsight memory* or *Compare side by side*) saw an empty question and did nothing. The final transcript is now committed like typed text (focus + blur). | None. |
| 2026-12-17 | **Live voice typing**: `components/mic_input.py` now shows a **Speak** button right above the box (no more collapsed "Voice input" section). While recording, the browser's live speech recognition writes the words into the box as you talk; on Stop the clip goes to `POST /transcribe` (OpenAI) and the accurate text replaces the draft. If the server fails, the live draft stays. Built with `st.components.v2`; falls back to `st.audio_input` if the component can't load (e.g. AppTest). | `editor()` signature unchanged. Live words need Chrome/Edge/Safari; Firefox gets the text on Stop. |
| 2026-12-17 | **Demo organisation is now Nimbus Software (IT Support & Helpdesk)**: demo users **Ravi** (expert), **Neha** (successor), **Priya** (admin); `prepare_demo` loads Ravi's first interview (`backend/data/demo_nimbus/`). The old Deccan Pharma data was wiped; that Accounts Payable dataset is now only the evaluation benchmark (`seed_memory --dataset pharma --bank eval-pharma`). Backend team updated `pages/demo.py` (Nimbus names and text; the **offline** switch still shows the scripted Accounts Payable sample, clearly labelled). | Pull before editing `pages/demo.py`. `sample_data.py` (offline) was left unchanged. |
| 2026-12-17 | **Frontend fixes by the backend team.** (1) A new voice recording now REPLACES the text box instead of appending; clearing a box also resets the recorder (`components/mic_input.py`). (2) The Ask box is emptied after each question (`pages/successor_home.py`). (3) **Stay logged in after refresh**: the token is kept in a `relaymind_session` cookie (this site only, `SameSite=Strict`, `Secure` on https, expires with the token); `restore()` re-validates it with `GET /auth/me`; logout deletes it (`components/auth_session.py`, `app.py`). (4) The frontend password check now matches the backend: 8+ characters, anything allowed. | Pull before editing those files. |
| 2026-12-17 | **Voice now uses OpenAI transcription.** New `POST /transcribe` (any member; multipart `audio` wav/webm/mp3/m4a/ogg ≤10 MB, `language` = `auto` or ISO code) → `{text, language}`; uses a vocabulary hint from the org's memory names + members, then fixes near-miss multi-word names ("Ready Logistics" → "Reddy Logistics"). Errors: 401, 413 too long, 415 format, 422 empty/no speech, 503 service down. Backend team replaced the browser speech component in `components/mic_input.py` with `st.audio_input` + `api_client.transcribe()` (works in every browser, not only Chrome/Edge). | Pull before editing `components/mic_input.py` / `api_client.py`. |
| 2026-12-17 | **No more temporary passwords.** Admin invites by email (`POST /org/members` → `{member, message}`, status `invited`); members set their own password with the new `POST /auth/activate`; reset-password returns the member to `invited`. Answers, interview questions and extracted facts now follow the user's language (Hindi, Telugu, Tamil, Hinglish…). **Mic fixed** (`components/mic_input.py`): final results only, repeated phrases collapsed, one recogniser at a time, each recording added once; 22 languages. Backend team added `pages/setup_account.py`, the Set up account link on login, the `activate()` client call, and updated `pages/admin_members.py` (Invite member, Status column). | Pull before editing those files. |
| 2026-12-17 | **v2 integrated and tested live** through the UI with a throw-away "QA Test Clinic" org (deleted afterwards): register (Healthcare → Clinic Front Desk), admin adds expert + successor (temporary passwords shown once), forced password change, expert interview on a chosen topic (5 facts), share freely (4 facts), successor Memory ON/OFF compare with a cited answer ("Dr. Ramesh · Session 1"), backend suggestions, one-click demo as Anjali. `DEMO_ANONYMOUS` switched to **false**. Backend team fixed the greeting in `components/ui.py` ("Welcome, Dr." → first name without titles). | Pull before editing `components/ui.py`. |
| 2026-12-16 | **v2: organisations, login, roles.** New `/auth/*`, `/org/*`, `/knowledge/topics`, `/knowledge/suggestions`, `/interview/sessions`; `/interview/start` takes `topic`; `/interview/*` expert-only and own sessions only; `/ask` and `/facts` credit the logged-in user (`asked_by`/`added_by` ignored); `/facts` accepts 4000 chars and returns `facts`. 25 department types. Demo organisation reachable only via `/auth/demo-login`. Spec files added in `pages/` and `components/` (spec only, not registered in `app.py`). | Build the v2 pages in the order above. Until then `DEMO_ANONYMOUS=true` keeps the current pages working. |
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
