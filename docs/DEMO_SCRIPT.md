# RelayMind: Live Demo Script

**Length:** about 6 minutes, with 4 "wow" moments. Each moment maps to a judging criterion.
**Story:** Suresh (Accounts Payable, 12 years) is retiring. Anjali takes over. It's month 2.

| # | Moment | Proves | Criterion |
|---|---|---|---|
| 1 | Same question, Memory OFF vs ON | memory turns generic advice into the company's real answer, with a source | Use of Hindsight (25%) |
| 2 | A changed fact shows old and new | memory keeps history; newest wins | Use of Hindsight, Technical (20%) |
| 3 | "I don't know" → interview → answered | **the agent learns**: a gap becomes knowledge within minutes | Innovation (30%), Use of Hindsight |
| 4 | Anjali adds a fact; conflict flagged | knowledge keeps growing after the expert leaves | Real-world impact (10%) |

---

## Before you present (10 minutes before)

From `backend/`:

```powershell
.\venv\Scripts\python -m uvicorn app.main:app --port 8000                        # terminal 1
.\venv\Scripts\python -m scripts.prepare_demo --yes --warm http://127.0.0.1:8000  # terminal 2: reset + smoke test
```

From `frontend/` (terminal 3):

```powershell
.\.venv\Scripts\python -m streamlit run app.py
```

Checklist:
- [ ] `prepare_demo` ends with **🎉 Demo ready** (all 3 smoke tests ✅).
- [ ] Browser at http://localhost:8501 → **Try the demo** → **Enter as Anjali**. The sidebar shows
      **Demo organization** and **Connected**. Keep a second browser window (or private window) logged
      in as **Suresh** (Try the demo → Enter as Suresh), so you can switch roles without logging out.
- [ ] Browser zoom ~110% so the room can read it. Close other tabs.
- [ ] Keep this script open on a second screen. Copy-paste the answers below; don't type them live.

> **Backup plan:** if the venue Wi-Fi or an API fails, use the **offline switch on the Try the demo page**. The
> UI runs on built-in sample data with the same story (no network needed). Say: *"I'm switching to
> the offline recording of the same flow."*

---

## 0. Opening (30 s)

> "Every company runs on knowledge that's in people's heads: which vendor always gets the tax code
> wrong, which report is really due on the 7th. When that person retires, it's gone. Handover
> documents get written in a rush and never read.
>
> RelayMind interviews the expert over several short sessions, remembers everything in
> **Hindsight**, and answers the successor's questions with the source. Today: Suresh from Accounts
> Payable is retiring, and Anjali has taken over."

Show the **Dashboard** briefly (90 facts, 15 of 18 topics covered). Optionally show the **Register** page:
"any team can sign up and pick one of 25 department types; each organisation's memory is private".

---

## 1. Memory OFF vs ON (1 min 15 s): the core proof

1. Open **Ask RelayMind**. Tick **Compare side by side**.
2. Click the suggested question **"My Lakshmi Chemicals invoice got rejected. Why?"**

> "It's month 2. Anjali's invoice from Lakshmi Chemicals was rejected. Same question, two ways.
> On the left, a normal AI with no memory: generic advice, check the PO, contact the vendor.
> On the right, with Hindsight memory: **Lakshmi Chemicals always prints HSN 2915; the correct
> code is 2905, fix it in SAP B1 before posting.** And here's where it came from:
> **Suresh, session 4, 20 November.**"

3. Expand the source card to show Suresh's original words.

> "Hindsight found this by meaning. Anjali never said 'HSN'."

---

## 2. A fact that changed (45 s)

Ask: **"Above what invoice value do I need the CFO's approval?"** (Compare can stay on.)

> "In session 2 Suresh said invoices above **5 lakh** need the CFO. In session 5 he said it was
> revised to **10 lakh**. RelayMind gives the current rule and shows the history, both cited. A
> plain RAG system would have returned both and let the model pick one."

---

## 3. The agent learns: gap → interview → answer (2 min): the highlight

**3a. Ask something nobody has explained yet.** Untick Compare. Ask:
**"How do I process import duty payments at customs?"**

> "RelayMind doesn't know, and it says so. It doesn't make anything up. And it has **logged this
> as a knowledge gap**."

*(Optional: ask "What is the capital of France?" → "That's outside what RelayMind covers." Off-topic
questions are not logged.)*

**3b. Interview Suresh.** Switch to the **Suresh** window, open **Expert workspace → Guided interview**,
keep **Let RelayMind choose**, click **Start or resume interview**. (The answer box has a 🎤 **Voice input** option.)

> "This is session 6 with Suresh. Look at the first question: RelayMind opens with **Anjali's
> unanswered question**, because memory has zero facts about imports and someone needs it. It's
> on the 'still to cover' list on the right."

Paste as Suresh's answer:

```
We pay customs duty online on ICEGATE from the HDFC current account, before the bill of entry is cleared. Our clearing agent is Mehta Clearing in Shamshabad; Rakesh there sends the duty challan. Book the duty against the import PO in SAP B1 so the IGST credit can be claimed.
```

> "It pulled out the facts, saved them to Hindsight as session 6, and marked Anjali's question
> as answered."

**3c. Catch a contradiction (optional, +40 s).** Paste:

```
By the way, the vendor ageing report now goes to the CFO on the 10th.
```

> "Suresh told us the 7th in session 5. RelayMind spots the conflict right away and asks which
> one is correct, quoting the earlier session." Then paste the clarification:

```
Sorry, the 7th is correct. The 10th is only in March because of year-end.
```

Click **End session**. The summary appears.

**3d. Ask again.** Switch back to the **Anjali** window, open **Ask RelayMind**, ask the customs question again.

> "A few minutes ago: 'I don't know.' Now there's a specific answer (ICEGATE, Mehta Clearing,
> Rakesh) cited to **Suresh, session 6**. That's the agent learning over time, using Hindsight
> as its memory."

---

## 4. Knowledge keeps growing (1 min)

On **Ask RelayMind**, expand **Add an update** and paste (as Anjali):

```
Lakshmi Chemicals has a new billing contact: Ravi, extension 214. Kiran left last month.
```

> "Suresh is gone, but the knowledge base keeps growing. RelayMind flags that this **replaces**
> what Suresh said in session 2 (Kiran, ext. 118)."

Ask **"Who is the billing contact at Lakshmi Chemicals?"**

> "Ravi, credited to Anjali, with a note that Suresh said Kiran in session 2. The newest fact
> wins and the history is kept."

Open **Knowledge map**:

> "Here's what the team's memory holds: facts per topic, every vendor, person and system, and
> the topics nobody has covered yet. Imports & customs is no longer empty."

---

## 5. Close (30 s)

> "RelayMind turns a retiring expert's head into a living, cited knowledge base. It interviews,
> remembers in Hindsight, answers only from memory, admits what it doesn't know, and turns those
> gaps into the next interview. It works for any team with tribal knowledge: finance, operations,
> support, IT. **The expert leaves. The knowledge stays.**"

---

## Likely judge questions

| Question | Answer |
|---|---|
| Isn't this just RAG? | Hindsight extracts **facts and entities** with time, links them across sessions, and searches four ways (meaning, keyword, entity graph, time). We use that to cite sources, prefer newer facts, detect contradictions, measure topic coverage and close gaps. Details: [HINDSIGHT.md](HINDSIGHT.md). |
| How do you stop hallucinations? | The LLM sees only recalled facts and must list which ones it used. Answers with no cited fact are never shown. Unanswerable questions get "I don't know". 20/20 on our test set, including 3 trap questions. |
| How is one company's data kept from another? | One Hindsight bank per team. The bank is always looked up on the server from the user's team, never taken from the request. |
| What does it cost? | `gpt-4o-mini` (≈1 small call per answer) + Hindsight Cloud usage. Embeddings and extraction are inside Hindsight. |
| What if the AI service is down? | Retries, fallback to `gpt-4o`, and quota-aware cool-down. Users see a clear message, never a stack trace. Memory OFF still works if Hindsight is down. |
| How did you test it? | 93 automated tests (no network) + 20-question evaluation + live checks on throw-away memory banks. See the README. |

---

## 3-minute video script

| Time | Screen | Voice-over |
|---|---|---|
| 0:00–0:20 | Title card, then Overview page | The problem: tribal knowledge walks out the door; RelayMind + Hindsight. |
| 0:20–0:55 | Ask, compare side by side, Lakshmi question, expand source | Moment 1: generic vs. "HSN 2915 → 2905", Suresh · Session 4. |
| 0:55–1:15 | CFO limit question | Moment 2: newest fact wins, history shown. |
| 1:15–2:15 | Customs question → "I don't know" → Interview (session 6 opens with it) → paste answer → Ask again → Session 6 source | Moment 3: the agent learns. |
| 2:15–2:40 | Add Ravi fact → conflict flagged → ask contact → Knowledge map | Moment 4: knowledge keeps growing. |
| 2:40–3:00 | Architecture diagram from the README, tagline | How Hindsight is used; "The expert leaves. The knowledge stays." |

Record at 1920×1080 and 110% browser zoom. Run `prepare_demo --yes` before recording so the
customs question starts unknown.
