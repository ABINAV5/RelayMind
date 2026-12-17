# Team video (about 3 minutes) · script, titles, thumbnail

Before recording, from `backend/`:
`.\venv\Scripts\python -m scripts.prepare_demo --yes --warm http://127.0.0.1:8000`, then start the frontend.
Two browser windows: **Neha** (Try the demo → Enter as Neha) and **Ravi** (private window → Enter as Ravi).
1080p, browser zoom 110%, notifications off. Don't read this word for word.

## 1. Intro (0:00–0:30)
**Screen:** your face + the RelayMind login page.
> "Hi, I'm [NAME], and with [TEAMMATES] I built RelayMind. When an experienced employee leaves,
> what they know leaves with them. RelayMind interviews the expert, remembers everything in
> Hindsight, and answers the new person's questions with the source."

## 2. The problem (0:30–1:00)
**Screen:** Neha → Ask RelayMind → tick **Compare side by side** → ask
"My VPN keeps disconnecting every few minutes. How do I fix it?" Point at the LEFT column.
> "This is Nimbus Software. Ravi, their IT lead, is leaving. Here's a normal AI with no memory:
> restart the router, contact IT. Useless for Neha on day one."

## 3. Live demo (1:00–2:30)
**a. Memory ON (1:00–1:20).** Point at the RIGHT column, expand the source.
> "With Hindsight memory: turn off IPv6, set MTU to 1400. And it shows where that came from:
> Ravi, session 1."

**b. "I don't know" (1:20–1:35).** Ask: "A new employee needs a Microsoft Teams phone number. How do I set that up?"
> "Nobody has explained this yet, so it says it doesn't know. No guessing. And it logs the question."

**c. The agent learns (1:35–2:10).** Ravi's window → Expert workspace → Start interview.
> "When Ravi opens his next interview, the first question is Neha's."

Paste (or use the 🎤 recorder): *Teams phone numbers are bought through our reseller, Softline. Raise a
request on their portal with the employee's name and department. It takes 2 working days, and only
Priya can approve the cost.* Show the saved facts (✓) and the "answered" note.
> "That's a Hindsight retain: facts, entities and the session, stored with the source."

**Optional 15 s, retain/recall in the terminal:** in `backend/` run
`.\venv\Scripts\python -m scripts.memory_proof`. It stores a fact (`retain`) and finds it again with a
differently worded question (`recall`), printing the source.

**d. Ask again (2:10–2:30).** Neha asks the Teams question again.
> "Same question, a minute later: Softline, 2 working days, Priya approves. Cited to Ravi, session 2.
> That's recall."

## 4. Takeaway (2:30–3:00)
**Screen:** Knowledge map, then your face.
> "What surprised us: the hardest part wasn't answering, it was knowing when NOT to answer.
> A question with no answer can look very similar to real knowledge. So the model only sees
> recalled facts and must cite them, and 'I don't know' becomes the next interview question.
> RelayMind: the expert leaves, the knowledge stays."

---

## 5 YouTube titles
1. My AI agent says "I don't know" and that's the feature
2. This agent interviews your IT lead before they quit
3. Same question, before and after agent memory (Hindsight)
4. Watch an AI agent learn from its own "I don't know"
5. I gave my company's handover process a memory

## Thumbnail prompt (Google Nano Banana, attach a team photo)
> Generate a viral YouTube thumbnail, 16:9. Left: a stressed new IT engineer at a desk, a laptop showing
> "VPN DISCONNECTED" in red. Right: the same person smiling at a laptop showing "Fix: IPv6 off, MTU 1400 ✓
> Source: Ravi, session 1". Big bold text: "IT REMEMBERED". A small glowing brain icon between them.
> Clean, high contrast, dark navy and lime green, the attached team member's face on the right.
> Video idea: an AI agent that interviews a leaving IT lead, remembers everything with agent memory,
> and answers the new engineer's questions with sources.
