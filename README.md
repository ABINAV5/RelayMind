# 🧠 RelayMind: Knowledge Keeper

> **"The expert leaves. The knowledge stays."**

RelayMind is an AI knowledge-handover agent with **persistent memory**, powered by
[Hindsight](https://hindsight.ai). It interviews an experienced employee over several sessions,
remembers everything they say, answers their successor's questions **with the source**, admits
what it doesn't know, and turns those gaps into the next interview. It gets better every session.

Built for **HackwithHyderabad 4.0: "AI Agents That Learn Using Hindsight"**.

| | |
|---|---|
| 🎯 **Answer accuracy** | **20 / 20** test questions (incl. 3 "should say I don't know", 2 changed facts), avg **2.8 s** |
| 🔎 **Retrieval** | **17 / 17** answerable questions recall the right fact *and* the right interview session |
| 🏢 **Multi-organisation** | any team registers, picks one of **25 department types**, and gets a **private memory bank**; roles: admin · expert · successor |
| 🧪 **Tests** | **120** automated backend tests (27 on security & isolation) + 7 frontend tests, no network needed |
| 📄 **Docs** | [How Hindsight is used](docs/HINDSIGHT.md) · [Live demo script](docs/DEMO_SCRIPT.md) · [Demo data](backend/data/README.md) |

---

## 📌 Contents

[Problem](#-the-problem) · [Solution](#-the-solution) · [Organisations & security](#-organisations-roles--security) · [Demo story](#-demo-story) ·
[Hindsight](#-how-hindsight-memory-is-used) · [Architecture](#-architecture) ·
[API](#-api) · [Getting started](#-getting-started) · [Demo day](#-demo-day-checklist) ·
[Quality](#-quality--evaluation) · [Structure](#-project-structure) · [Team](#-team-workflow) ·
[Roadmap](#-roadmap)

---

## ❗ The Problem

Every company runs on **tribal knowledge**: the vendor who always prints the wrong tax code, the
report that is *really* due on the 7th, the person you actually call when the bank portal is down.
It lives in experienced employees' heads. When they resign or retire, it walks out the door.

Handover documents are rushed, incomplete and rarely re-read. The successor learns the hard way:
rejected invoices, missed deadlines, repeated mistakes.

## 💡 The Solution

Three agents share one memory:

| Stage | Agent | What it does |
|---|---|---|
| **1. Capture** | 🎤 **Interviewer** | Runs short interview sessions with the expert. Before each question it reads memory: what's known, which topics are still empty, and which questions the successor couldn't get answered. It asks follow-ups, **catches contradictions** ("In session 1 you said Friday, now Thursday. Which is correct?") and stores every answer with its source. |
| **2. Answer** | 💬 **Answerer** | The successor asks in plain language. It recalls facts by meaning and answers **only from them, with the source** (*Suresh · Session 4 · 20 Nov 2026*). If a fact changed, it gives the newest and shows the history. If memory has no answer, it says **"I don't know"** and logs a knowledge gap. Off-topic questions are politely refused. |
| **3. Grow** | ✍️ **Updater** | Anyone on the team can add what they learn ("Lakshmi's new billing contact is Ravi, ext. 214"). It rejects non-facts, **flags what the new fact replaces**, and keeps the history. |

Plus a **🗺 Knowledge Map** of everything memory holds: facts per topic, every vendor, person and
system, open gaps and recent changes.

### ⭐ Memory ON / OFF

The Ask page can answer the same question side by side:

| Memory OFF (plain LLM) | Memory ON (Hindsight) |
|---|---|
| *"Invoices can be rejected for discrepancies in the amount, missing information or incorrect PO numbers. Contact the vendor's accounts department."* | *"Lakshmi Chemicals consistently uses the wrong HSN code 2915 instead of the correct 2905 for isopropyl alcohol. Correct it to 2905 in SAP B1 and add a note in the remarks before posting."* 📎 **Suresh · Session 4 · 20 Nov 2026** |

---

## 🏢 Organisations, Roles & Security

Any team can use RelayMind for its own handover:

1. An **admin registers the organisation** and picks what it does from **25 department types**
   (Accounts Payable, Payroll, HR Operations, IT Support, Software Engineering, Customer Support,
   Sales, Procurement, Warehouse, Manufacturing, Quality, Clinic Front Desk, Nursing, Pharmacy,
   Retail Store, Restaurant Kitchen, School Administration, Banking Branch, Legal & Compliance…).
   Each type has its own **topic checklist** ([departments.json](backend/data/departments.json)): it
   decides what the Interviewer asks experts about and which questions are suggested to successors.
2. The admin **invites members by email**. No password is created for them: each person opens
   **Set up your account**, enters the invited email and chooses their own password.
   - **Experts** (senior people) are interviewed by RelayMind on a topic they choose, or **share
     freely** in their own words. Each expert sees only their own sessions.
   - **Successors** (new joiners) ask questions, get suggestions for what's already known, and add updates.
3. Typing or **🎤 speaking**: recordings are transcribed by OpenAI (`gpt-4o-mini-transcribe`, fallback
   `whisper-1`) with a vocabulary hint built from the organisation's own names, so vendor names, people
   and codes come out right. Auto-detect handles mixed Hindi-English; 20 languages. Audio is not stored.

**Security:**
- **Passwords:** hashed with scrypt.
- **Login tokens:** signed JWTs with a 12-hour expiry. The user is re-checked on every request, so
  deactivating a user locks them out immediately.
- **Login attempts:** rate-limited, with a generic error that doesn't reveal whether an account exists.
- **Organisation isolation:** **every** organisation has its own Hindsight memory bank, and the bank,
  team and role are always taken from the logged-in user, never from the request. Tests check that
  one organisation can't see another's members, gaps, sessions or knowledge.

The **demo** (Deccan Pharma: Suresh and Anjali) is a separate, read-only organisation reached through
one-click demo logins (`/auth/demo-login`). Set `DEMO_ENABLED=false` to hide it.

---

## 🎬 Demo Story

- **Company:** Deccan Pharma Ltd, a mid-sized pharma company in Hyderabad (fictional)
- **Expert:** **Suresh**, Senior AP Executive, 12 years, retiring next month
- **Successor:** **Anjali**, new AP Executive
- **Memory:** 5 interview sessions (22 answers) on vendor quirks, GST/HSN, TDS, MSME rules,
  approvals, payment runs and year-end, with two facts that **changed** between sessions

In session 4 Suresh mentions that **Lakshmi Chemicals** always prints the wrong **HSN code**. In
month 2, Anjali's Lakshmi invoice is rejected; RelayMind answers in seconds, citing Suresh, session 4.
Then the agent **learns live**: a question it couldn't answer becomes the opening question of
Suresh's next interview, and minutes later it is answered with *Suresh · Session 6*.
The **one-click live demo** uses a second story, **Nimbus Software** (IT support): Ravi, the IT lead,
is leaving and Neha takes over. Full walkthrough: **[docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md)**.
The Deccan Pharma dataset above is the evaluation benchmark (`seed_memory --dataset pharma --bank eval-pharma`).

---

## 🧩 How Hindsight Memory Is Used

Hindsight is the core of RelayMind, not an add-on. **Full write-up: [docs/HINDSIGHT.md](docs/HINDSIGHT.md).**

| Hindsight operation | Used by | Purpose |
|---|---|---|
| **`retain`** with `metadata` (person, session, date, topic, entity), `tags`, `timestamp`, `document_id` | Loader, Interviewer (async), Updater (sync) | Every fact is stored with its source, so every answer can be cited. Hindsight extracts facts and entities and embeds them; we never handle vectors. |
| **`recall`** (citable `world`/`experience` facts) | Answerer, Interviewer, Updater | Find facts by meaning, keyword, entity and time; detect contradictions and conflicts; avoid repeat questions. |
| **`list_memories`** + `topic:*` tags | Interviewer, Knowledge Map | Measure topic coverage → find gaps (imports, expenses, audits) and drive the next question. |
| **One bank per team** | everything | Organisation isolation: the bank is always looked up on the server from the caller's team. |

**The learning loop:**

```mermaid
flowchart LR
    Q["Successor asks"] --> R{"Hindsight recall:<br/>do facts answer it?"}
    R -- yes --> A["Answer + source"]
    R -- no --> G["'I don't know'<br/>gap logged"]
    G --> I["Next interview opens<br/>with that question"]
    I --> S["Answer retained<br/>in Hindsight"]
    U["Successor adds a fact"] --> S
    S --> R
```

Decisions we made after measuring Hindsight (details in [HINDSIGHT.md](docs/HINDSIGHT.md)):
- **"I don't know" needs reasoning, not a score cut-off.** An unrelated question ("Lakshmi's bank
  account number?") can match related rules as strongly as a real answer (0.77), so the LLM must
  confirm the recalled facts actually answer the question.
- Hindsight's background summaries carry no source, so we cite only original facts.
- Newest dated fact wins; older versions are shown as history, both cited.

---

## 🏗 Architecture

```mermaid
flowchart LR
    subgraph FE["Frontend · Streamlit"]
        P1["Ask<br/>Memory ON/OFF"]
        P2["Interview"]
        P3["Knowledge map"]
    end

    subgraph BE["Backend · FastAPI"]
        API["REST API<br/>team resolved server-side"]
        ANS["Answerer"]
        INT["Interviewer"]
        UPD["Updater"]
        MAP["Knowledge map"]
        LLM["OpenAI client<br/>retry · fallback · quota cool-down"]
        MEM["Hindsight wrapper<br/>store · recall · list"]
    end

    HS[("Hindsight Cloud<br/>bank per team")]
    OAI[["OpenAI<br/>gpt-4o-mini → gpt-4o"]]
    DB[("App DB<br/>SQLite / Postgres<br/>users · sessions · gaps · conflicts")]

    P1 & P2 & P3 -->|HTTP JSON| API
    API --> ANS & INT & UPD & MAP
    ANS & INT & UPD & MAP --> MEM --> HS
    ANS & INT & UPD & MAP --> LLM --> OAI
    API --> DB
```

**Why two stores?** Knowledge goes to **Hindsight**: it needs meaning-based search, entities,
history and citations. App records go to a **normal database**: users and roles, session numbers,
unanswered questions, conflict log. They need exact lookups and must never appear in an answer as
if they were facts.

**Why no agent framework?** Each agent step is one structured JSON call with validation,
a retry on malformed output, and mapping of every cited fact number back to a real memory (invented
numbers are dropped). Plain Python keeps that logic explicit and unit-testable with fake LLM and
memory objects.

| Layer | Technology |
|---|---|
| Memory | **Hindsight Cloud** (fact and entity extraction, embeddings, 4-way recall) |
| LLM | **OpenAI** `gpt-4o-mini` (primary), `gpt-4o` (fallback) |
| Backend | Python 3.11+, **FastAPI**, Pydantic, SQLAlchemy 2 |
| App database | SQLite (local) / Postgres, e.g. Supabase (deployment) |
| Frontend | **Streamlit** |
| Quality | pytest, ruff · built with Claude Code, managed in Band AI desktop |

---

## 🔌 API

Interactive docs at `http://127.0.0.1:8000/docs` when the backend runs.

| Endpoint | Purpose | Typical time |
|---|---|---|
| `GET /health` | OpenAI, Hindsight and database status | < 1 s (cached 30 s) |
| `GET /auth/departments` · `POST /auth/register` · `POST /auth/login` · `POST /auth/demo-login` · `GET /auth/me` · `POST /auth/change-password` | organisations and login (public / logged in) | < 1 s |
| `GET/PATCH /org` · `GET/POST /org/members` · `PATCH /org/members/{id}` · `POST /org/members/{id}/reset-password` | admin: organisation and members | < 1 s |
| `GET /knowledge/topics` · `GET /knowledge/suggestions` · `GET /interview/sessions` | expert topic chooser, successor suggestions, my sessions | ~2 s |
| `POST /transcribe` | voice recording (multipart `audio`, `language`) → text, using the org's names as a hint | 2–5 s |
| `POST /ask` | `{question, use_memory}` → answer, `sources`, `known`, `confidence`, `gap_logged` | ~3 s |
| `POST /interview/start` | start or resume the expert's next session → first question, covered/gap topics, open gaps | ~3 s |
| `POST /interview/answer` | expert's answer → saved facts, contradictions, resolved gaps, next question | 3–5 s |
| `POST /interview/end` | close session → summary | ~2 s |
| `POST /facts` | team member adds a fact → stored, replaced facts (conflicts) | 4–8 s |
| `GET /knowledge/map` | topics, entities, open gaps, recent conflicts | ~2 s (first load ~7 s) |

Every endpoint except health, departments, register, login and demo-login needs
`Authorization: Bearer <token>`. Errors are always JSON `{"detail": "…"}`: 401 not logged in ·
403 wrong role · 422 invalid input · 404 not found (or not in your organisation) · 409 conflict ·
429 too many login attempts · 503 AI/memory service down · 500 unexpected.
Full contract: [frontend/BACKEND_STATUS.md](frontend/BACKEND_STATUS.md).

---

## 🚀 Getting Started

**Prerequisites:** Python 3.11+, Git, an [OpenAI API key](https://platform.openai.com/api-keys),
and a [Hindsight Cloud](https://ui.hindsight.ai) API key. The key must be a Cloud memory key from
*Connect → Create API Key*, not an Inference key.

### ⚡ One-click start (Windows)

Double-click **`start_relaymind.bat`** in the project folder. The first run takes a few minutes. It:

1. finds Python 3.10 or newer,
2. creates `backend\venv` and `frontend\.venv` and installs the packages. A venv copied from another PC is rebuilt automatically.
3. creates `.env` from `.env.example` and opens it in Notepad: paste your `OPENAI_API_KEY` and `HINDSIGHT_API_KEY`, save, and close Notepad.

Every run then starts the backend and the frontend in two windows and opens http://localhost:8501.
To stop RelayMind, close those two windows. Running the file again while RelayMind is running just opens the browser.

> **Sharing the project as a zip?** Leave out `.env` (it holds your API keys), `backend\venv`,
> `frontend\.venv` and `backend\relaymind.db`. The start file recreates all of them.

### 1. Clone and configure

```powershell
git clone https://github.com/ABINAV5/RelayMind.git
cd RelayMind
Copy-Item .env.example .env        # macOS/Linux: cp .env.example .env
```

Fill in `.env` (shared by backend and frontend, **never committed**):

| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | OpenAI key |
| `OPENAI_PRIMARY_MODEL` / `OPENAI_FALLBACK_MODEL` | default `gpt-4o-mini` / `gpt-4o` |
| `HINDSIGHT_API_KEY` | Hindsight **Cloud** API key |
| `HINDSIGHT_URL` | `https://api.hindsight.ai` |
| `HINDSIGHT_BANK_ID` | memory bank for the demo team (default `accounts-team`) |
| `DATABASE_URL` | default `sqlite:///./relaymind.db`; Postgres URL for deployment |
| `JWT_SECRET` | random secret (min 32 chars) that signs login tokens: `python -c "import secrets;print(secrets.token_urlsafe(48))"` |
| `TOKEN_HOURS` / `DEMO_ENABLED` / `DEMO_ANONYMOUS` | login lifetime (12) · show the demo (true) · token-less requests act as demo users (**false** when deployed) |
| `BACKEND_HOST` / `BACKEND_PORT` / `BACKEND_URL` | where the API runs / where the frontend finds it |

### 2. Backend

```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate                       # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python -m scripts.check_connections           # ✅ OpenAI, ✅ Hindsight
python -m scripts.seed_memory --reset         # load Suresh's 5 sessions (~75 s)
uvicorn app.main:app --port 8000              # http://127.0.0.1:8000/docs
```

### 3. Frontend (second terminal)

```powershell
cd frontend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py                          # http://localhost:8501
```

The sidebar shows **Connected** when the backend is reachable. **Demo mode** runs the UI on
built-in sample data with no backend, as an offline fallback.

---

## 🎬 Demo Day Checklist

From `backend/`, about 10 minutes before presenting:

```powershell
python -m scripts.prepare_demo                                   # shows what a reset would erase
python -m scripts.prepare_demo --yes --warm http://127.0.0.1:8000
```

`prepare_demo` checks both keys, resets the memory bank and live app data, reloads Suresh's 5
sessions, smoke-tests the three demo moments (HSN answer cites session 4 · CFO limit shows old and
new · customs question logged as a gap) and warms the server. It never erases anything without
`--yes`. Then follow **[docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md)**.

---

## ✅ Quality & Evaluation

From `backend/`:

| Command | What it checks | Latest result |
|---|---|---|
| `python -m pytest -q` | 120 unit and API tests with fake LLM and memory: agents, endpoints, login, roles, **organisation isolation**, bad input, services down, crashes, double submit, empty memory | ✅ 120 passed |
| `python -m scripts.org_check` | live: register a new IT-support org, add members, interview on a chosen topic, share freely, cited answer, and a second org can't see it (temporary DB + banks) | ✅ |
| `python -m ruff check .` | lint | ✅ clean |
| `python -m scripts.evaluate --mode recall` | Hindsight retrieval on 20 test questions | ✅ 17/17 |
| `python -m scripts.evaluate --mode answer` | full answers vs expected terms and cited session | ✅ 20/20, 2.8 s avg |
| `python -m scripts.interview_check` | live interview on a throw-away bank: gap first, contradiction, clarification | ✅ |
| `python -m scripts.updater_check` | live "Grow" on a throw-away bank: conflict flagged, newest wins | ✅ |

Robustness built in:
- OpenAI calls retry, fall back to `gpt-4o`, and skip a model whose quota is exhausted.
- Malformed AI output is retried once; invented fact numbers are discarded.
- Answers are never shown without a cited fact.
- Inputs are validated after trimming whitespace.
- Every error is returned as a JSON message.

---

## 📁 Project Structure

```
RelayMind/
├── README.md · CLAUDE.md · .env.example
├── docs/
│   ├── HINDSIGHT.md            # how Hindsight memory is used (submission write-up)
│   └── DEMO_SCRIPT.md          # live demo + 3-minute video script
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI app, routers, JSON error handler
│   │   ├── config.py           # settings from the root .env
│   │   ├── agents/             # answerer · interviewer · updater · knowledge_map · topics (18-topic checklist)
│   │   ├── api/                # auth · org · ask · interview · facts · knowledge · health · deps (login, roles, org isolation)
│   │   ├── security.py         # scrypt passwords, JWT tokens, login rate limit
│   │   ├── memory/client.py    # Hindsight wrapper: store_fact · recall · list_facts · reflect
│   │   ├── llm/openai_client.py# retry · fallback · quota cool-down
│   │   └── db/                 # SQLAlchemy models: orgs, teams, users, sessions, turns, gaps, conflicts
│   ├── data/                   # departments.json (25 types) · demo: Suresh's 5 sessions + 20 test questions
│   ├── scripts/                # seed_memory · evaluate · prepare_demo · check_connections · *_check
│   └── tests/                  # 120 tests
└── frontend/                   # Streamlit: app.py, pages/ (Ask, Interview, Knowledge map), api_client.py
    └── BACKEND_STATUS.md       # live contract + change log between backend and frontend
```

---

## 👥 Team Workflow

| Member | Area | Folders |
|---|---|---|
| **Member A**, Memory & Backend | Hindsight wrapper, OpenAI client, API, database | `backend/app/memory`, `llm`, `api`, `db` |
| **Member B**, Agents | Interviewer, Answerer, Updater, Knowledge map | `backend/app/agents` |
| **Member C**, Frontend & Demo | Streamlit UI, demo | `frontend/`, `docs/DEMO_SCRIPT.md` |

- The frontend talks to the backend only through `frontend/api_client.py`.
- The contract and every backend change are recorded in
  [`frontend/BACKEND_STATUS.md`](frontend/BACKEND_STATUS.md). Read it before changing an API call.
- Pull before you start, commit small changes often, and keep secrets in `.env` only.

---

## 🗺 Roadmap

| Phase | Description | Status |
|---|---|---|
| 0 | Setup: structure, config, LLM and Hindsight clients | ✅ |
| 1 | Memory proof: store and recall in Hindsight; app database; `/health` | ✅ |
| 2 | Demo data: 5 interview sessions, 2 planted contradictions, 20 test questions (17/17 recall) | ✅ |
| 3 | Answerer: sourced answers, "I don't know", Memory ON/OFF | ✅ |
| 4 | Interviewer: follow-ups, gaps, contradictions, closes successor's gaps | ✅ |
| 5 | Updater: add facts, flag conflicts, newer wins, history kept | ✅ |
| 6 | Frontend + Knowledge map, tested end to end | ✅ |
| 7 | Testing & polish: 20/20, edge cases, lint, demo prep | ✅ |
| 8 | Docs: README, Hindsight write-up, demo script | ✅ |
| 9 | Organisations, login, roles, 25 department types, separate demo (backend) | ✅ |
| 10 | v2 frontend: login/register/demo pages, role portals, mic input; integrated and tested end to end | ✅ |
| Next | Deployment (Render + Streamlit Cloud + Supabase Postgres), `reflect`-based summaries | ⬜ |

---

## 🌍 Real-World Impact

- **Faster onboarding:** answers in seconds instead of weeks of trial and error, each one traceable to the person who knew it.
- **Lower risk:** process knowledge survives resignations and retirements; nothing is made up.
- **Living documentation:** gaps found by real questions drive the next interview; successors keep it current.
- **Path to adoption:** one memory bank per team means a company can roll it out team by team (finance, operations, support, IT) with the same app.

---

<p align="center"><i>Built for HackwithHyderabad 4.0 with Hindsight · The expert leaves. The knowledge stays.</i></p>
