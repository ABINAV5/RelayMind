# Knowledge Keeper — Project Context for Claude Code

## ⚠️ READ THIS FIRST: DO NOT START BUILDING YET

This file gives you the full context of our hackathon project. **Do not write, generate, or scaffold any code until we explicitly say "start building" (or "go ahead with Phase X").**

When you first read this file, your job is only to:
1. Read and understand this whole document.
2. Read the official Hindsight docs (https://hindsight.vectorize.io/) and GitHub repo (https://github.com/vectorize-io/hindsight) so you know the real API (client library, memory banks, how to store/recall/reflect). **Do not guess API names — verify them from the docs.**
3. Reply with:
   - A short summary of what you understood (5–8 lines).
   - Any questions or unclear points.
   - A proposed folder structure and a phase-by-phase plan (no code).
   - Anything in this plan you think is risky or should change.
4. **Then stop and wait for our approval.**

Even after approval, work **one phase at a time**. At the end of each phase, show what you did, how to run/test it, and wait for us to say "next phase" before continuing. Ask before installing new dependencies, creating accounts, or making big architectural changes.

---

## 1. The Hackathon

- **Event:** HackwithHyderabad 4.0 — "AI Agents That Learn Using Hindsight"
- **Goal:** Build an AI agent with **persistent memory** that remembers past interactions and gets better over time.
- **Required tech:**
  - **Hindsight** (memory system by Vectorize) — mandatory, must be central to the project.
  - **Band AI desktop** — mandatory (we use it to manage our coding agents during the build).
- **LLM:** Groq (fast, free tier). Recommended models: `openai/gpt-oss-120b` or `qwen/qwen3-32b`. **The agent must handle function-calling / tool-calling errors gracefully (retries, fallbacks).**
- **Rules:** Must solve a real business problem (not a student project). Must clearly demonstrate how Hindsight memory is used.

### Judging criteria
| Criteria | Weight | What it means for us |
|---|---|---|
| Innovation | 30% | Fresh idea, beyond a basic chatbot |
| Use of Hindsight Memory | 25% | Memory is central; agent visibly improves over time |
| Technical Implementation | 20% | Clean, well-architected, working code; handles edge cases |
| User Experience | 15% | Intuitive UI; demo tells a compelling story |
| Real-world Impact | 10% | Solves a genuine problem; path to adoption |

### Submission requirements
- GitHub repo with **clean, documented code** and a good README
- Demo video of the agent in action
- **Live demo to judges** (so it must actually run — not a mockup)
- Written explanation of how Hindsight memory is used

---

## 2. The Project: Knowledge Keeper

**Domain:** Operations & Support → *Knowledge Handover Agent*

**One-line pitch:** When an experienced employee leaves, their knowledge stays. Knowledge Keeper interviews the expert over several sessions, remembers everything using Hindsight, and answers questions for their successor.

**Tagline:** *"The expert leaves. The knowledge stays."*

### The problem
Companies run on undocumented "tribal knowledge" in experienced employees' heads (vendor quirks, process tricks, who to call). When someone resigns/retires, it's lost. Handover documents are rushed, incomplete, and never re-read.

### Demo scenario (use this for data and testing)
- **Company:** A mid-sized pharma company in Hyderabad.
- **Expert:** *Suresh* — Accounts Payable, 12 years, retiring next month.
- **Successor:** *Anjali* — new AP executive.
- **Key planted fact:** Vendor *Lakshmi Chemicals* always puts the wrong HSN code on invoices; Suresh fixes it manually before upload. This is mentioned in interview session 4.
- **Demo moment:** In month 2, Anjali's Lakshmi Chemicals invoice is rejected. She asks the agent → it answers in seconds, citing "Suresh, session 4".

---

## 3. What the System Does (3 phases of the product)

### A. Capture — Interviewer Agent
- Conducts **multiple short interview sessions** with the expert (chat).
- **Recalls** what's already captured from Hindsight before each question.
- Asks **smart follow-up questions**, referencing earlier sessions ("Last time you said Vendor X is unreliable — is Vendor Y the same?").
- Detects **gaps** (topics not yet covered) and suggests them.
- Detects **contradictions** ("Earlier you said reports are due on the 5th, now the 7th — which is correct?").
- **Stores** each answer in Hindsight with metadata: person, topic, entity (vendor/client/system), session number, date.

### B. Answer — Answerer Agent
- Successor asks a question in plain language.
- **Recalls** relevant memories from Hindsight (by meaning, not keywords).
- Answers **with source attribution** (who said it, which session, date).
- If nothing relevant is found or confidence is low → says **"I don't know"** honestly and logs the question as a knowledge gap. **Never hallucinate.**

### C. Grow — Updater
- Successor can add new facts ("Their new billing contact is Ravi, ext. 214").
- New facts are stored; conflicts with older facts are flagged; newer facts take priority while history is kept.

---

## 4. Must-Have Demo Feature: Memory ON/OFF Toggle

The UI must have a toggle to answer the same question:
- **Memory OFF** → plain LLM answer (generic, unhelpful).
- **Memory ON** → Hindsight-powered answer (specific, sourced).

This before/after comparison is our main proof for the 25% "Use of Hindsight" criterion.

---

## 5. Proposed Tech Stack (open to your suggestions before building)

| Layer | Choice |
|---|---|
| Memory | Hindsight (Cloud, via API key) — one memory bank per team/department (e.g. `accounts-team`) |
| LLM | Groq API (`openai/gpt-oss-120b` primary, `qwen/qwen3-32b` fallback) |
| Agent framework | LangChain / LangGraph (Interviewer agent + Answerer agent sharing the same memory) |
| Backend | Python, FastAPI |
| Frontend | Streamlit (3 screens: Interview mode, Ask mode, Knowledge map) |
| Config | `.env` for `GROQ_API_KEY`, `HINDSIGHT_API_KEY`, `HINDSIGHT_URL` — **never hardcode or commit secrets**; provide `.env.example` |

### Proposed folder structure
```
knowledge-keeper/
├── backend/
│   ├── main.py              # FastAPI app
│   ├── memory/              # Hindsight client wrapper (store, recall, reflect)
│   ├── agents/              # interviewer.py, answerer.py, updater.py
│   ├── llm/                 # Groq client with retry/fallback logic
│   └── config.py
├── frontend/
│   └── app.py               # Streamlit UI
├── data/
│   ├── interviews/          # 5 synthetic interview transcripts (Suresh)
│   └── test_questions.json  # 15–20 questions with expected answers
├── scripts/
│   ├── seed_memory.py       # load transcripts into Hindsight
│   └── evaluate.py          # run test questions, report accuracy
├── tests/
├── .env.example
├── requirements.txt
└── README.md
```

---

## 6. Build Phases (one at a time, wait for approval between phases)

- **Phase 0 — Setup:** project structure, requirements, `.env.example`, config loading.
- **Phase 1 — Memory proof:** minimal script that creates a Hindsight bank, stores one fact, and recalls it with a differently-worded question. *Nothing else gets built until this works.*
- **Phase 2 — Synthetic data:** 5 realistic interview transcripts for Suresh (real-sounding vendors, invoice numbers, GST/HSN details, contacts, problems), 1–2 planted contradictions, 15–20 test questions with expected answers. Realism matters a lot for judging.
- **Phase 3 — Answerer agent:** recall → answer with source → "I don't know" fallback. Plus memory ON/OFF mode.
- **Phase 4 — Interviewer agent:** recall → find gaps → follow-up question → store with metadata → contradiction detection.
- **Phase 5 — Updater (Grow):** add new facts, flag conflicts.
- **Phase 6 — Frontend:** Streamlit with Interview mode, Ask mode (with memory toggle), Knowledge map.
- **Phase 7 — Testing & polish:** run evaluation script, handle edge cases (empty memory, unknown questions, Groq errors/timeouts, contradictions), clean code, docstrings.
- **Phase 8 — README & docs:** problem, architecture diagram (Mermaid), setup steps, how Hindsight is used (dedicated section), demo script.

### Priority if time runs short
1. Hindsight store + recall ✅ must
2. Answerer with sources ✅ must
3. Memory ON/OFF comparison ✅ must
4. Interviewer with follow-ups ⭐ should
5. Contradiction detection ⭐ impressive
6. Knowledge map / voice input 💡 only if spare time

---

## 7. Coding Guidelines

- Keep scope tight: **one department (Accounts Payable), one expert (Suresh), one successor (Anjali)**. Polished and working > big and broken.
- Clean, readable, modular code with docstrings and type hints.
- Wrap all Groq calls with retries and graceful error messages (function-calling errors are expected).
- Wrap all Hindsight calls with clear error handling.
- Every answer shown to the user must include its memory source.
- No secrets in code or commits.
- Prefer simple solutions; explain any non-obvious design decision in comments or the README.
- After each phase: tell us exactly how to run and test what you built.

---

## Reminder
**Do not start building. First: read this file and the Hindsight docs, then reply with your summary, questions, and plan — and wait for our go-ahead.**
