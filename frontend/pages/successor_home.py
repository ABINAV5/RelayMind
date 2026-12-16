"""
RelayMind — SUCCESSOR workspace (role: successor = the new person taking over).   SPEC ONLY.

Reuse the existing Ask page (pages/2_Ask.py) for the answering part, with these changes:

1. Suggested questions come from the backend, NOT from demo files:
   GET /knowledge/suggestions -> {"department", "suggestions": [{question, topic, slug, fact_count}],
   "message"} — only topics that already have knowledge. If empty, show `message`.
   (Remove the hard-coded 20 demo questions / Suresh / Lakshmi texts from live mode.)
2. Question box + 🎤 mic (components/mic_input.py). POST /ask {"question", "use_memory"}
   (no more "asked_by": the backend uses the logged-in user).
   Keep the Memory ON/OFF side-by-side compare. Show `gap_logged` message only when true.
3. "Add an update" (what you learned) + 🎤 mic -> POST /facts {"text"}; show message, facts, conflicts.
4. "My open questions": from GET /knowledge/map -> gaps where asked_by == my name, with
   "An expert will be asked about this in their next interview".
5. Source cards: "<person> · Session N · date", or "<person> · added later" when session is null.
"""
