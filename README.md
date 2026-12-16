# 🧠 RelayMind — Knowledge Keeper

> **"The expert leaves. The knowledge stays."**

RelayMind is an AI knowledge-handover agent with **persistent memory**, powered by [Hindsight](https://hindsight.vectorize.io/).
It interviews an experienced employee over several sessions, remembers everything they say, and later answers their successor's questions — **with sources**.

Built for **HackwithHyderabad 4.0 — "AI Agents That Learn Using Hindsight"**.

> 🚧 **Status:** Project structure is ready. Implementation is in progress phase by phase (see [Roadmap](#-roadmap)).

---

## 📌 Table of Contents

- [The Problem](#-the-problem)
- [Our Solution](#-our-solution)
- [Demo Scenario](#-demo-scenario)
- [How Hindsight Memory Is Used](#-how-hindsight-memory-is-used)
- [Architecture](#-architecture)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [Team Workflow](#-team-workflow)
- [Roadmap](#-roadmap)

---

## ❗ The Problem

Every company runs on **tribal knowledge**: the vendor who always sends the wrong code, the report that is *really* due on the 7th, the person you actually call when the portal is down.
This knowledge lives in the heads of experienced employees. When they resign or retire, it walks out the door.

Handover documents are rushed, incomplete, and rarely re-read. The successor learns the hard way — through rejected invoices, missed deadlines, and repeated mistakes.

## 💡 Our Solution

RelayMind captures, answers, and grows team knowledge in three stages:

| Stage | Agent | What it does |
|---|---|---|
| **1. Capture** | 🎤 Interviewer | Runs short interview sessions with the expert. Recalls what is already known, asks smart follow-ups, finds **gaps**, and flags **contradictions**. Stores every answer in Hindsight with metadata (person, topic, entity, session, date). |
| **2. Answer** | 💬 Answerer | The successor asks in plain language. The agent recalls relevant memories by **meaning**, answers **with source attribution** ("Suresh, session 4"), and says **"I don't know"** honestly when memory has no answer — no hallucinations. |
| **3. Grow** | ✍️ Updater | The successor adds new facts over time. Conflicts with older facts are flagged; newer facts take priority while history is kept. |

### ⭐ Memory ON / OFF toggle

The same question can be answered two ways, side by side:

- **Memory OFF** → plain LLM answer — generic and unhelpful.
- **Memory ON** → Hindsight-powered answer — specific, accurate, and sourced.

This is the clearest proof of what persistent memory adds.

---

## 🎬 Demo Scenario

- **Company:** A mid-sized pharma company in Hyderabad
- **Expert:** **Suresh** — Accounts Payable, 12 years, retiring next month
- **Successor:** **Anjali** — new AP executive

During interview **session 4**, Suresh mentions that vendor **Lakshmi Chemicals** always puts the wrong **HSN code** on its invoices, and he fixes it manually before upload.

**Month 2:** Anjali's Lakshmi Chemicals invoice is rejected. She asks RelayMind:

> *"Why was the Lakshmi Chemicals invoice rejected?"*

RelayMind answers in seconds — explaining the HSN code issue and how to fix it — citing **"Suresh, session 4"**.

---

## 🧩 How Hindsight Memory Is Used

Hindsight is the **core** of RelayMind, not an add-on.

| Operation | Where | Purpose |
|---|---|---|
| **Store** | Interviewer, Updater | Every captured fact is saved to a shared team memory bank (e.g. `accounts-team`) with metadata: person, topic, entity, session number, date. |
| **Recall** | Interviewer, Answerer | Before asking a question, the Interviewer recalls what is already known to avoid repeats and to ask follow-ups. The Answerer recalls memories relevant to the successor's question. |
| **Reflect** | Interviewer, Answerer | Reasoning over stored memories to detect gaps, contradictions, and to compose sourced answers. |

Because both agents share **one memory bank**, knowledge captured from the expert is instantly available to the successor — and the system keeps improving as more sessions and updates are added.

> A detailed write-up will be added once the memory layer is implemented.

---

## 🏗 Architecture

```mermaid
flowchart LR
    subgraph Frontend["Frontend (Streamlit)"]
        UI1[Interview Mode]
        UI2[Ask Mode<br/>Memory ON/OFF]
        UI3[Knowledge Map]
    end

    subgraph Backend["Backend (FastAPI)"]
        API[REST API]
        INT[Interviewer Agent]
        ANS[Answerer Agent]
        UPD[Updater Agent]
        LLM[OpenAI Client<br/>retry + fallback]
        MEM[Hindsight Wrapper]
    end

    HS[(Hindsight<br/>Memory Bank)]
    OPENAI[[OpenAI API]]

    UI1 & UI2 & UI3 -->|HTTP| API
    API --> INT & ANS & UPD
    INT & ANS & UPD --> LLM
    INT & ANS & UPD --> MEM
    LLM --> OPENAI
    MEM --> HS
```

---

## 🛠 Tech Stack

| Layer | Technology |
|---|---|
| Memory | **Hindsight** (Vectorize) |
| LLM | **OpenAI** — `gpt-4o-mini` (primary), `gpt-4o` (fallback), set in `.env`. Embeddings are handled inside Hindsight. |
| Agents | Python (LangChain / LangGraph — to be finalized) |
| Backend | **FastAPI** |
| Frontend | **Streamlit** |
| Dev tooling | Band AI desktop, Claude Code |

---

## 📁 Project Structure

```
RelayMind/
├── .env.example            # Template for the shared environment file
├── .gitignore
├── CLAUDE.md               # Project context for AI coding assistants
├── README.md
│
├── backend/                # API, agents, memory, data, scripts
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py         # FastAPI entry point
│   │   ├── config.py       # Loads settings from the root .env
│   │   ├── memory/
│   │   │   └── client.py   # Hindsight wrapper (store / recall / reflect)
│   │   ├── agents/
│   │   │   ├── interviewer.py
│   │   │   ├── answerer.py
│   │   │   └── updater.py
│   │   └── llm/
│   │       └── openai_client.py  # OpenAI calls with retries + model fallback
│   ├── data/
│   │   ├── interviews/     # Synthetic interview transcripts (Suresh)
│   │   └── test_questions.json
│   ├── scripts/
│   │   ├── seed_memory.py  # Load transcripts into Hindsight
│   │   └── evaluate.py     # Run test questions and report accuracy
│   └── tests/
│
└── frontend/               # Streamlit UI (talks to backend over HTTP)
    ├── requirements.txt
    ├── app.py              # Streamlit entry point
    ├── api_client.py       # Single place for all backend calls
    ├── pages/              # Interview, Ask, Knowledge Map
    └── components/         # Reusable UI pieces
```

---

## 🚀 Getting Started

### Prerequisites

- Python **3.10+**
- Git
- An **OpenAI** API key — <https://platform.openai.com/api-keys>
- A **Hindsight** API key and URL — <https://hindsight.vectorize.io>

### 1. Clone the repository

```bash
git clone https://github.com/ABINAV5/RelayMind.git
cd RelayMind
```

### 2. Configure environment variables

One shared `.env` file at the project root is used by both backend and frontend.

```bash
# macOS / Linux
cp .env.example .env

# Windows (PowerShell)
Copy-Item .env.example .env
```

Then open `.env` and fill in your keys:

| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | Your OpenAI API key |
| `OPENAI_PRIMARY_MODEL` | Main model (default `gpt-4o-mini`) |
| `OPENAI_FALLBACK_MODEL` | Fallback model (default `gpt-4o`) |
| `HINDSIGHT_API_KEY` | Your Hindsight API key |
| `HINDSIGHT_URL` | Hindsight API URL |
| `HINDSIGHT_BANK_ID` | Memory bank name (default `accounts-team`) |
| `BACKEND_HOST` / `BACKEND_PORT` | Where the FastAPI server runs |
| `BACKEND_URL` | URL the frontend uses to reach the backend |

> ⚠️ **Never commit `.env`.** It is already listed in `.gitignore`.

### 3. Run the backend

```bash
cd backend
python -m venv venv
# Windows: venv\Scripts\activate    |   macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python -m scripts.check_connections   # verify OpenAI + Hindsight keys
python -m scripts.init_db             # create tables + demo users
python -m scripts.seed_memory --reset # load Suresh's interviews (clean demo state)
uvicorn app.main:app --reload         # API docs: http://127.0.0.1:8000/docs
```

Run the tests with `python -m pytest` (no real API calls are made).

### 4. Run the frontend

In a second terminal:

```bash
cd frontend
python -m venv .venv
# Windows: .venv\Scripts\activate    |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py                  # opens http://localhost:8501
```

The frontend reads `BACKEND_URL` from the root `.env`. The sidebar shows **Connected** when the
backend is reachable; the **Demo mode** toggle runs the UI on sample data without a backend.

---

## 🎬 Demo Day Checklist

Run from `backend/` about 10 minutes before presenting:

```bash
python -m pytest -q                                   # 93 tests, no network
python -m scripts.evaluate --mode answer              # 20/20 expected, ~3 s per answer
python -m scripts.prepare_demo                        # shows what a reset would erase
python -m scripts.prepare_demo --yes --warm http://127.0.0.1:8000   # reset + reload + smoke test + warm up
```

`prepare_demo` checks both API keys, resets the memory bank, reloads Suresh's 5 sessions,
and checks the three demo moments: the Lakshmi Chemicals HSN answer citing session 4, the
updated CFO limit showing old and new values, and an unknown question being logged as a gap.
It never erases live data without `--yes`.

**Quality checks:** `python -m ruff check .` (lint) · `python -m scripts.interview_check` and
`python -m scripts.updater_check` (live agent checks on throw-away banks).

---

## 👥 Team Workflow

We are a team of three. Each person owns a separate area so we rarely touch the same files.

| Member | Area | Folders |
|---|---|---|
| **Member A** — Memory & Backend | Hindsight wrapper, OpenAI client, config, API | `backend/app/memory/`, `backend/app/llm/`, `backend/app/main.py`, `backend/app/config.py` |
| **Member B** — Agents | Interviewer, Answerer, Updater | `backend/app/agents/` |
| **Member C** — Frontend & Demo | Streamlit UI, synthetic data, demo | `frontend/`, `backend/data/` |

### Git rules

1. **Never push directly to `main`.** Work on your own branch:
   ```bash
   git checkout -b feat/frontend      # or feat/memory, feat/agents
   ```
2. Commit small and often, with clear messages.
3. Open a **Pull Request** into `main`; another teammate reviews it before merging.
4. Pull the latest `main` before starting new work:
   ```bash
   git checkout main && git pull
   ```
5. The frontend talks to the backend **only through `frontend/api_client.py`**. Agree on API request/response shapes early so frontend work can use mock data until the backend is ready.

---

## 🗺 Roadmap

| Phase | Description | Status |
|---|---|---|
| 0 | Setup — structure, requirements, env, config | ✅ Done |
| 1 | Memory proof — store a fact in Hindsight and recall it with a differently-worded question; app database; `/health` | ✅ Done |
| 2 | Synthetic data — 5 interview transcripts, planted contradictions, 20 test questions, loaded into Hindsight (17/17 recall) | ✅ Done |
| 3 | Answerer agent — sourced answers, "I don't know" fallback, Memory ON/OFF (19/20 on the test set) | ✅ Done |
| 4 | Interviewer agent — follow-ups, gap detection, contradiction detection, closes successor's knowledge gaps | ✅ Done |
| 5 | Updater — add new facts, flag conflicts (newer wins, history kept) | ✅ Done |
| 6 | Frontend — Interview mode, Ask mode, Knowledge map; `GET /knowledge/map`; tested end to end | ✅ Done |
| 7 | Testing & polish — 20/20 on the test set, edge cases, error handling, lint, demo prep script | ✅ Done |
| 8 | Docs — final README, architecture, demo script and video | ⬜ Not started |

---

## 🌍 Real-World Impact

- **Faster onboarding:** successors get answers in seconds instead of weeks of trial and error.
- **Lower risk:** critical process knowledge survives resignations and retirements.
- **Living documentation:** knowledge keeps growing as the successor adds new facts.
- **Applicable anywhere:** finance, operations, support, IT — any team with tribal knowledge.

---

<p align="center"><i>Built with ❤️ for HackwithHyderabad 4.0 using Hindsight by Vectorize</i></p>
