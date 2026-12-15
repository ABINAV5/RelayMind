# Demo data: Suresh's knowledge handover

Synthetic but realistic data for the demo scenario. The company and people are
fictional; the processes (GST, HSN, TDS, MSME, e-invoicing, SAP B1) reflect real
Indian Accounts Payable practice.

| | |
|---|---|
| **Company** | Deccan Pharma Ltd, a mid-sized pharma company in Hyderabad |
| **Expert** | Suresh, Senior AP Executive, 12 years, retiring next month |
| **Successor** | Anjali, new AP Executive |
| **Data** | 5 interview sessions (3–27 Nov 2026), 22 question/answer turns |

## Interview sessions (`interviews/session_N.json`)

| # | Date | Theme | Highlights |
|---|---|---|---|
| 1 | 3 Nov | Role and monthly calendar | Three-way match (2% tolerance), key dates, Friday payment run (HDFC, 2 PM cut-off), contacts |
| 2 | 6 Nov | Approvals and advances | Approval matrix, down payments, vendor contacts (Kiran at Lakshmi Chemicals, ext. 118), credit memos |
| 3 | 13 Nov | Vendor quirks | Reddy Logistics (late invoices, GTA reverse charge), MSME 45-day rule and 43B(h), Godavari Glass duplicates, Bharat Lab AMC |
| 4 | 20 Nov | GST and TDS | **Lakshmi Chemicals wrong HSN 2915 → 2905** (the planted demo fact), e-invoice IRN, GSTR-2B mismatches, TDS 194Q/194C/194J |
| 5 | 27 Nov | Escalations and year-end | Portal outages, vendor bank-change fraud check, year-end, and two **changed facts** |

Each turn records `topic` and `entity`; these become Hindsight tags
(`topic:gst-hsn`, `entity:lakshmi chemicals`) and source metadata.
Later questions refer back to earlier sessions, like the Interviewer agent will.

## Planted contradictions

| ID | Topic | Earlier | Later (wins) |
|---|---|---|---|
| C1 | Ageing report to CFO | Session 1: the 5th | Session 5: the 7th, after TDS is deposited |
| C2 | CFO approval limit | Session 2: above ₹5 lakh | Session 5: above ₹10 lakh (revised for the new CFO) |

## Test questions (`test_questions.json`)

20 questions Anjali might ask, each with an expected answer, the terms it must
contain and the session it should cite:

- 1 planted demo question, 2 paraphrases, 10 direct, 2 multi-hop, 2 contact lookups
- 2 contradiction questions (the newest session must win)
- 3 **unknown** questions that must get an honest "I don't know"

## Loading and checking

```powershell
cd backend
.\venv\Scripts\python -m scripts.seed_memory --reset   # load into Hindsight (~75 s)
.\venv\Scripts\python -m scripts.evaluate --mode recall
```

Latest recall result: **17/17** answerable questions retrieve the right facts
and the right source session. The unknown questions still return *some*
similar facts (the bank-account question scores 0.77, as high as real
answers), so the Answerer must ask the LLM whether the facts actually answer
the question before replying.
