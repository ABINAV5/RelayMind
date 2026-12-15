# Frontend guide: backend status and what to build next

> **This is the shared file between backend and frontend.**
> The backend team updates it after every backend change.
> Frontend developer: check it before starting work. It tells you which
> endpoints are live and which frontend file to work on next.

**Last updated:** 2026-12-16 · **Backend phase:** Phase 1 done ✅ (memory proven, `/health` live). Next: Phase 2 (synthetic data) and Phase 3 (`/ask`).

---

## 👉 Build next (frontend)

| # | File | What to do | Why now |
|---|---|---|---|
| 1 | `api_client.py` | Build **mock mode first** (`FRONTEND_MOCK=1`). Every function returns realistic fake data that matches the contract in its docstring. | Only `/health` is live so far; mocks unblock everything else. |
| 2 | `app.py` | Home page + shared sidebar. **`health()` is live, so use the real backend for it** (see below). | Gives the app its skeleton. |
| 3 | `components/memory_toggle.py`, `components/source_card.py`, `components/chat.py` | Small reusable pieces. | The pages depend on them. |
| 4 | `pages/2_Ask.py` | Ask screen with the Memory ON/OFF comparison. | **Most important demo screen.** The backend builds `/ask` next. |
| 5 | `pages/1_Interview.py` | Interview chat. | Backend builds `/interview/*` after `/ask`. |
| 6 | `pages/3_Knowledge_Map.py` | Overview page. | Lowest priority. |

When an endpoint below turns ✅, switch that function in `api_client.py`
from mock to the real HTTP call and test the page against the real backend.

---

## Endpoint status

Legend: ⬜ not started · 🟡 in progress · ✅ live (use the real backend) · ⚠️ changed (read the notes)

| Endpoint | `api_client` function | Used by | Status | Notes |
|---|---|---|---|---|
| `GET /health` | `health()` | `app.py` sidebar | ✅ ⚠️ | Live. Extra fields added: `memory`, `database`, `errors`. `status` can be `"degraded"`. See the change log. |
| `POST /ask` | `ask()` | `pages/2_Ask.py` | ⬜ | Next backend target (Phase 3) |
| `POST /facts` | `add_fact()` | `pages/2_Ask.py` | ⬜ | Phase 5 |
| `POST /interview/start` | `start_interview()` | `pages/1_Interview.py` | ⬜ | Phase 4 |
| `POST /interview/answer` | `send_answer()` | `pages/1_Interview.py` | ⬜ | Phase 4 |
| `POST /interview/end` | `end_interview()` | `pages/1_Interview.py` | ⬜ | Phase 4 |
| `GET /knowledge/map` | `get_knowledge_map()` | `pages/3_Knowledge_Map.py`, `app.py` | ⬜ | Phase 6 |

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
| 2026-12-16 | **`GET /health` is live.** Response: `{"status": "ok" \| "degraded", "memory_bank": "accounts-team", "llm": "ok" \| "error", "memory": "ok" \| "error", "database": "ok" \| "error", "errors": {"memory": "…"}}`. Cached for 30s. | Implement `health()` for real. Sidebar: green "Connected" when `status == "ok"`; amber "Degraded" listing the services in error; red "Backend offline" on connection error. |
| 2026-12-16 | App database added (users, interview sessions, knowledge gaps, conflicts). Demo users seeded: Suresh (expert), Anjali (successor), Admin. | None yet. Login comes in the deployment phase. |
| 2026-12-16 | Created this guide. | Start with mock mode in `api_client.py`. |
| 2026-12-15 | Config, Gemini client (retry + fallback) and Hindsight wrapper built. No HTTP endpoints yet. | None. Keep using mocks. |
| 2026-12-15 | LLM switched from Groq to Google Gemini (`gemini-3.5-flash`). | None. The API contract is unchanged. |
