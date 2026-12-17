# RelayMind: Live Demo Script (Nimbus Software)

**Length:** about 5 minutes. **Story:** Nimbus Software, a 150-person company in Hyderabad.
**Ravi**, the IT lead for 10 years, is leaving next month. **Neha** is the new IT support engineer.
**Priya** is the admin.

| # | Moment | Proves |
|---|---|---|
| 1 | Same question, Memory OFF vs ON | memory turns generic advice into the company's real answer, with a source |
| 2 | "I don't know" → interview → answered | **the agent learns**: a gap becomes knowledge in minutes |
| 3 | A fact changes | newest fact wins, history is kept |
| 4 | Neha adds an update | knowledge keeps growing after the expert leaves |
| 5 | Off-topic question | it stays on topic |

---

## Before you present (10 minutes before)

From `backend/`:

```powershell
.\venv\Scripts\python -m uvicorn app.main:app --port 8000                          # terminal 1
.\venv\Scripts\python -m scripts.prepare_demo --yes --warm http://127.0.0.1:8000    # terminal 2
```

From `frontend/` (terminal 3): `.\.venv\Scripts\python -m streamlit run app.py`

`prepare_demo` loads Ravi's first interview (VPN, new joiners, Outlook/printer, internet outages,
backups, admin rights) and checks the demo works. It must end with **🎉 Demo ready**.

Open **two browser windows** (the second one private/incognito):
- Window A: http://localhost:8501 → **Try the demo** → **Enter as Neha**
- Window B: http://localhost:8501 → **Try the demo** → **Enter as Ravi**

Zoom the browser to ~110%. Keep this script on a second screen and **paste** the answers below.

> **Backup plan:** if the internet fails, use the **Offline demo** switch on the Try the demo page
> (a scripted Accounts Payable example, no network needed).

---

## 0. Opening (30 s)

> "Every company runs on knowledge that's only in people's heads: which VPN setting fixes the
> drops, who to call when the internet dies. When that person leaves, it's gone.
> RelayMind interviews the expert, remembers everything in Hindsight, and answers the new
> person's questions with the source. Today: Ravi, the IT lead at Nimbus Software, is leaving."

## 1. Memory OFF vs ON (1 min) · Window A (Neha)

Open **Ask RelayMind**, tick **Compare side by side**, ask:
> **My VPN keeps disconnecting every few minutes. How do I fix it?**

> "Left: a normal AI with no memory. Restart your router, contact IT. Right: with Hindsight memory:
> turn off IPv6 and set MTU to 1400. And it shows where that came from: Ravi, session 1."

## 2. The agent learns (2 min)

**a.** Window A (Neha), untick Compare, ask:
> **A new employee needs a Microsoft Teams phone number. How do I set that up?**

> "Nobody has explained this yet, so it says 'I don't know' and logs it. No guessing."

**b.** Window B (Ravi): **Expert workspace → Guided interview → Let RelayMind choose → Start**.
> "Ravi's next interview opens with Neha's question."

Paste Ravi's answer:
```
Teams phone numbers are bought through our reseller, Softline. Raise a request on their portal with the employee's name and department. It takes 2 working days, and only Priya can approve the cost.
```
> "The facts are saved to Hindsight, and Neha's question is marked as answered."

**c.** Wait ~10 seconds. Window A (Neha) asks the Teams question again.
> "A minute ago: I don't know. Now: Softline, 2 working days, Priya approves. Cited to Ravi, session 2."

## 3. A fact changes (40 s) · Window B (Ravi), same interview

Paste:
```
The nightly backup now runs at 1 AM, not 11 PM.
```
> "Ravi told us 11 PM in session 1. RelayMind spots it and asks which is correct."

Paste:
```
Yes, 1 AM is correct now. We moved it because the backup was slowing down late-night work.
```
Click **End session**. Window A (Neha) asks: **When does the backup run?**
> "1 AM, and it shows the older 11 PM as history."

## 4. Knowledge keeps growing (40 s) · Window A (Neha)

**Ask RelayMind → Add an update**, paste:
```
Our Airtel manager is now Kavitha. Deepak moved to the Chennai office.
```
> "It flags that this replaces what Ravi said." Then ask: **Who is our Airtel manager?** → Kavitha,
> with Deepak shown as history.

## 5. Stays on topic (10 s)

Ask: **What's the weather in Hyderabad today?** → *"That's outside what RelayMind covers."*

Optionally open the **Knowledge map**: facts per topic, and the topics nobody has covered yet.

## 6. Close (20 s)

> "RelayMind turns an expert's head into a cited knowledge base. It interviews, remembers in
> Hindsight, answers only from memory, admits what it doesn't know, and turns those gaps into the
> next interview. Any team can register, pick its department, and its memory stays private.
> The expert leaves. The knowledge stays."

---

## Likely judge questions

| Question | Answer |
|---|---|
| Isn't this just RAG? | Hindsight extracts **facts and entities** with time, links them across sessions and searches four ways (meaning, keyword, entities, time). We use that to cite sources, prefer newer facts, catch contradictions and find empty topics. See [HINDSIGHT.md](HINDSIGHT.md). |
| How do you stop hallucinations? | The LLM sees only recalled facts and must cite them; uncited answers are dropped; unanswerable questions get "I don't know". |
| Can one company see another's data? | No. Each organisation has its own Hindsight memory bank, always chosen by the server from the logged-in user. |
| Do you use LangChain? | No. Each agent step is one structured AI call with checks in plain Python. Faster and easier to test. |
| What does it cost? | `gpt-4o-mini` ≈ 3–4 paise per question; voice (`gpt-4o-mini-transcribe`) ≈ ₹1.80 per 1,000 spoken words. |
