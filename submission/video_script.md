# Team video (3 minutes) · script, titles, thumbnail

Before recording, from `backend/`:
`python -m scripts.prepare_demo --yes --warm http://127.0.0.1:8000`, then start the frontend.
Use two browser windows: one logged in as **Anjali** (Try the demo → Enter as Anjali), one as **Suresh**.
1080p, browser zoom 110%, notifications off. Don't read this word for word.

## 1. Intro (0:00–0:30)
**Screen:** your face + the RelayMind login page.
> "Hi, I'm [NAME], and with [TEAMMATES] I built RelayMind. When an experienced employee leaves,
> what they know leaves with them. RelayMind interviews the expert, remembers everything in
> Hindsight, and answers their successor's questions with the source."

## 2. The problem (0:30–1:00)
**Screen:** Anjali → Ask RelayMind → tick **Compare side by side** → click
"My Lakshmi Chemicals invoice got rejected. Why?". Point at the LEFT column.
> "Here's a normal AI with no memory. Generic advice: check the PO, call the vendor.
> Useless when your invoice is rejected today."

## 3. Live demo (1:00–2:30)
**a. Memory ON (1:00–1:25).** Point at the RIGHT column, expand the source.
> "With Hindsight memory: Lakshmi Chemicals always prints HSN 2915, the right code is 2905, fix it
> in SAP B1. And it shows where that came from: Suresh, session 4."

**b. "I don't know" (1:25–1:40).** Ask: "How do I process import duty payments at customs?"
> "Nobody has explained this yet, so it says it doesn't know. No guessing. And it logs the question."

**c. The agent learns (1:40–2:15).** Switch to the Suresh window → Expert workspace → Start interview.
> "When Suresh opens his next interview, the first question is Anjali's."

Paste: *We pay customs duty online on ICEGATE from the HDFC current account, before the bill of entry
is cleared. Our clearing agent is Mehta Clearing in Shamshabad; Rakesh there sends the challan.*
Show the saved facts (✓) and the "resolved" note. Optionally use the 🎤 recorder instead of pasting.
> "Under the hood that's a Hindsight retain: facts, entities and the session, stored with the source."

**Show retain/recall live (15 s, optional but recommended):** cut to a terminal in `backend/` running
`.\venv\Scripts\python -m scripts.memory_proof`. It stores a fact in Hindsight (`retain`) and finds
it again with a differently worded question (`recall`), printing the source "Suresh · Session 4".
> "Here's retain and recall on their own: store a fact, ask in different words, get it back with its source."

**d. Ask again (2:15–2:30).** Back to Anjali, ask the customs question again.
> "Same question, two minutes later: a real answer, cited to Suresh, session 6. That's recall."

## 4. Takeaway (2:30–3:00)
**Screen:** Knowledge map, then your face.
> "What surprised us: the hardest part wasn't answering, it was knowing when NOT to answer.
> A question with no answer looked 77% similar to real ones. So the model only sees recalled
> facts and must cite them, and 'I don't know' becomes the next interview question.
> RelayMind: the expert leaves, the knowledge stays."

---

## 5 YouTube titles
1. My AI agent says "I don't know" and that's the feature
2. This agent interviews retiring employees so their knowledge stays
3. Same question, before and after agent memory (Hindsight demo)
4. Watch an AI agent learn from its own "I don't know"
5. I gave my company's handover process a memory

## Thumbnail prompt (Google Nano Banana, attach a team photo)
> Generate a viral YouTube thumbnail, 16:9. Left: a worried new employee at a desk with a red
> "INVOICE REJECTED" stamp. Right: the same person smiling at a laptop showing "HSN 2905 ✓ Source:
> Suresh, session 4". Big bold text: "IT REMEMBERED". Small glowing brain icon between them. Clean,
> high contrast, dark navy and lime green colours, the attached team member's face on the right.
> Video idea: an AI agent that interviews a retiring expert, remembers everything with agent memory,
> and answers the new employee's questions with sources.
