# How RelayMind Uses Hindsight Memory

RelayMind's whole job is to **remember**: what an expert explained weeks ago, who said it, when,
and what has changed since. All of that lives in [Hindsight](https://hindsight.ai). This document
explains exactly what we store, how we retrieve it, and how the agent visibly improves as memory grows.

---

## 1. Hindsight vs. a database vs. plain RAG

| | Normal database | Vector DB / plain RAG | **Hindsight (what we use)** |
|---|---|---|---|
| Stores | exact rows | text chunks + embeddings | **facts, entities, time, links** extracted from what was said |
| Finds "invoice rejected" → "wrong HSN code" | ❌ | ✅ | ✅ |
| Knows "Lakshmi Chem" and "Lakshmi Chemicals" are one vendor | ❌ | ❌ | ✅ entity resolution |
| Keeps history when a fact changes | only if you build it | ❌ (both chunks just sit there) | ✅ dated facts + background consolidation |
| Search | exact match | similarity | **4 strategies combined**: semantic, keyword, entity graph, time; then re-ranked |

We never create embeddings ourselves: Hindsight extracts facts and entities with its own model,
embeds them and indexes them. Our LLM (OpenAI `gpt-4o-mini`) is used only by our agents to reason
over what Hindsight returns.

---

## 2. Memory layout: one bank per team

```mermaid
flowchart LR
    subgraph DB["App database (who is who)"]
        ORG[Organisation] --> TEAM[Team: Accounts Payable<br/>hindsight_bank_id = accounts-team]
        TEAM --> U1[Suresh · expert]
        TEAM --> U2[Anjali · successor]
    end
    subgraph HS["Hindsight Cloud (what is known)"]
        BANK[(Bank: accounts-team)]
    end
    TEAM -- "bank looked up server-side<br/>for every request" --> BANK
```

- **Every registered organisation gets its own memory bank** (`org-<random id>`), created at
  registration with a **mission** built from its department type and description, e.g. *"Preserve the
  practical, undocumented knowledge of the IT Support & Helpdesk team at Northwind Tech…"*
  ([`backend/app/api/auth.py`](../backend/app/api/auth.py)). The demo organisation uses `accounts-team`.
- The department type's **topic checklist** (25 types, `backend/data/departments.json`) becomes the
  `topic:*` tags: it drives gap detection, the expert's topic chooser and successor suggestions.
- **Organisation isolation:** the bank used by a request is always resolved on the server from the
  caller's team ([`backend/app/api/deps.py`](../backend/app/api/deps.py)), never taken from the
  request. One company's knowledge can't be read by another, even with a crafted request.
- Users, sessions, unanswered questions and conflict logs are *not* knowledge. They live in a
  normal database (SQLite locally, Postgres when deployed), because they need exact lookups and
  must never show up in an answer as if they were facts.

---

## 3. What we store (`retain`)

Every piece of knowledge goes through one function, `MemoryStore.store_fact`:

```python
client.retain(
    bank_id="accounts-team",
    content="Interviewer: Are there GST issues with Lakshmi Chemicals?\n"
            "Suresh: They always write HSN 2915; the correct code is 2905. I fix it before upload…",
    context="Accounts Payable handover interview with Suresh, session 4: GST, HSN codes…",
    timestamp=datetime(2026, 11, 20, 11, 0),           # when it was said
    document_id="suresh-s4-t1",                         # stable id: re-loading updates, never duplicates
    metadata={"person": "Suresh", "session": "4", "date": "2026-11-20",
              "topic": "gst-hsn", "entity": "Lakshmi Chemicals"},   # returned with every result → citations
    tags=["person:suresh", "session:4", "topic:gst-hsn", "entity:lakshmi chemicals"],  # server-side filters
)
```

| Field | Why |
|---|---|
| `content` = question + answer | The interviewer's question gives Hindsight context to extract precise facts from a short answer. |
| `metadata` | Comes back on every recalled fact, so every answer can say **"Suresh · Session 4 · 20 Nov 2026"**. |
| `tags` | Hindsight filters on tags (not metadata). We use them for per-vendor recall and to measure **topic coverage**. |
| `timestamp` | Lets the newest version of a fact win. |
| `document_id` | Re-running the loader updates the same memories instead of duplicating them. |

**Who writes memory:**

| Writer | When | Source shown later |
|---|---|---|
| Loader (`scripts/seed_memory.py`) | 5 historical interview sessions (22 answers) | Suresh · Session N |
| **Interviewer agent** | every answer in a live session | Suresh · Session 6 |
| **Updater agent** | a team member adds a fact ("new billing contact is Ravi") | Anjali · added later |

From the 22 interview answers, Hindsight extracted **90 citable facts** and dozens of entities
(vendors, people, systems, regulations).

Live interview answers are stored with `retain_async=True`, so the next question appears in
~3–5 s while Hindsight finishes extraction in the background. The Updater stores synchronously, so
the very next question can already use the new fact.

---

## 4. How we retrieve (`recall` and `list_memories`)

### Answering a question (Answerer agent)

```mermaid
sequenceDiagram
    participant A as Anjali
    participant API as FastAPI /ask
    participant HS as Hindsight
    participant LLM as gpt-4o-mini
    A->>API: "My Lakshmi Chemicals invoice got rejected. Why?"
    API->>HS: recall(query, types=[world, experience])
    HS-->>API: facts ranked by meaning, keyword, entity, time + metadata
    API->>LLM: ONLY these numbered facts → JSON {known, answer, used_facts, superseded_facts}
    LLM-->>API: known=true, used_facts=[1]
    API-->>A: "…HSN 2915 instead of 2905, correct it in SAP B1…" 📎 Suresh · Session 4 · 2026-11-20
```

Design decisions we made after measuring Hindsight's behaviour (Phase 1–3 experiments):

1. **Only citable fact types.** Hindsight also builds consolidated `observation` summaries in the
   background. They carry no metadata, so we recall `world` and `experience` facts only: every
   sentence we show can be traced to a person and a session.
2. **"I don't know" is decided by reasoning, not by a score.** Hindsight's final score is a rank
   (the top hit is always 1.0), and even the semantic score overlaps: *"What is Lakshmi Chemicals'
   bank account number?"* matches the vendor-bank-change rules at 0.77, as high as real answers.
   So the LLM must confirm that the recalled facts *actually answer* the question. If they don't,
   RelayMind says "I don't know" and logs the question as a knowledge gap. It never bluffs.
3. **Changed facts.** If two recalled facts disagree (CFO limit 5 lakh in session 2, 10 lakh in
   session 5), the newest date wins and the older one is shown as history, both cited:
   > *You need the CFO's approval for invoices above 10 lakh rupees. Note: this was updated.
   > Earlier, Suresh said: "Invoices above 5 lakh rupees require approval…" (Session 2, 2026-11-06).*

### Interviewing (Interviewer agent)

Before every question, the Interviewer reads memory three ways:

| Read | Hindsight call | Used for |
|---|---|---|
| What is already known about this answer's subject | `recall(question + answer)` | detect **contradictions** ("In session 1 you said Friday, now Thursday. Which is correct?") and avoid repeat questions |
| Which topics have no facts yet | `list_memories` → count `topic:*` tags over an 18-topic checklist | find **gaps** (imports/customs, employee expenses, audits) |
| What was said in earlier sessions | `recall("most important things Suresh explained")` | open each session by connecting to earlier ones |

### Knowledge map

`GET /knowledge/map` reads every fact with `list_memories` and aggregates topic tags and the
entities Hindsight extracted into a coverage view: facts per topic, a vendor/person/system
directory, open gaps and recent changes.

### `reflect`

We tested Hindsight's `reflect` (it produced an excellent organised summary in ~7 s). We chose
`recall` + our own grounded prompt for answers because every sentence must be traceable to a
cited fact and the response must be fast (~3 s). `reflect` is a natural next step for
"summarise everything about vendor X" reports.

---

## 5. How the agent gets better over time

```mermaid
flowchart LR
    Q["Anjali asks a question"] --> R{"recall: do the facts<br/>answer it?"}
    R -- yes --> ANS["Sourced answer"]
    R -- no --> GAP["'I don't know' +<br/>knowledge gap logged"]
    GAP --> INT["Next interview with Suresh<br/>opens with that question"]
    INT --> RET["Answer retained in Hindsight<br/>(session 6, tags, entities)"]
    RET --> R
    UPD["Anjali adds a fact<br/>(Updater)"] --> RET
```

This loop is the core of the project, and it can be shown live
(see [DEMO_SCRIPT.md](DEMO_SCRIPT.md)):

1. Anjali asks *"How do I process import duty payments at customs?"* → **"I don't know"**, gap logged.
2. The next interview with Suresh **opens with that exact question**, because it is an open gap
   and "Imports & customs" has 0 facts in memory.
3. Suresh answers. It is retained in Hindsight and the gap is marked resolved.
4. Anjali asks again → a **specific answer citing "Suresh · Session 6"**.

The memory also *corrects itself*: when a fact changes, either in an interview (contradiction
detected and clarified) or through the Updater (conflict flagged), the newer fact wins and the
history stays visible.

---

## 6. Evidence

| Measurement | Result | How to reproduce (from `backend/`) |
|---|---|---|
| Store + recall with differently-worded question | ✅ cites Suresh · Session 4 | `python -m scripts.memory_proof` |
| Retrieval: right facts and right session in top 5 | **17 / 17** answerable questions | `python -m scripts.evaluate --mode recall` |
| Full answers (recall + LLM), 20 test questions incl. 3 "unknown" and 2 changed facts | **20 / 20**, avg 2.8 s | `python -m scripts.evaluate --mode answer` |
| Memory OFF vs ON, same question | generic advice vs. "HSN 2915 → 2905, fix in SAP B1", sourced | Ask page → *Compare side by side* |
| Interview: gap first, contradiction caught, clarification resolved | ✅ | `python -m scripts.interview_check` (throw-away bank) |
| Grow: new contact replaces old, history kept | ✅ Ravi (Anjali) + "Earlier, Suresh said: Kiran" | `python -m scripts.updater_check` (throw-away bank) |

---

## 7. Hindsight calls at a glance

| Hindsight operation | Where in our code | Purpose |
|---|---|---|
| `create_bank` | `MemoryStore.ensure_bank` | one bank per team, with a domain mission |
| `retain` (sync) | `store_fact` ← seed loader, Updater | historical interviews, successor updates |
| `retain` (async) | `store_fact(wait=False)` ← Interviewer | fast live interview turns |
| `recall` (citable types) | Answerer, Interviewer, Updater | answers, contradiction and conflict checks |
| `list_memories` | `list_facts` ← Interviewer, Knowledge map | topic coverage, gaps, entity directory |
| `reflect` | `memory_checks.py` (evaluation only) | tested; candidate for summary reports |
| `delete_bank` | demo reset, throw-away test banks | clean, repeatable demos and tests |
