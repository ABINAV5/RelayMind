"""
RelayMind — Ask Mode (Answer + Grow). Used by the SUCCESSOR (Anjali).

THIS IS THE MOST IMPORTANT DEMO SCREEN.

WHAT TO BUILD
-------------
1. Header: "💬 Ask RelayMind" + subtitle "Answers from Suresh's knowledge, with sources".

2. MEMORY ON/OFF TOGGLE (components/memory_toggle.py) at the top.
   - ON  -> answers use Hindsight memory (specific, sourced).
   - OFF -> plain LLM answer (generic).
   - Also a "⚖️ Compare side-by-side" checkbox: when checked, send the same
     question twice (use_memory=False and True) and show two columns:
       left  "🚫 Without memory"  (grey styling)
       right "🧠 With Hindsight memory" (highlighted styling)
     This before/after comparison is the main proof for the judges.

3. Question input (st.chat_input or text_input + button).
   Suggested question buttons for the demo, e.g.:
     "Why was the Lakshmi Chemicals invoice rejected?"
     "Who do I call when the vendor portal is down?"
     "When is the monthly GST reconciliation due?"
   -> api_client.ask(question, use_memory, asked_by="Anjali")

4. Answer display:
   - The answer text.
   - Confidence badge (high = green, medium = amber, low = red).
   - Sources list using components/source_card.py
     (e.g. "📎 Suresh · Session 4 · 20 Nov 2026" + excerpt in an expander).
   - If known == False: show a clear "🤷 I don't know — this has been logged as
     a knowledge gap." message (st.info). Never show a made-up answer.
   - When use_memory == False: show a small caption "No memory used — generic answer".

5. Chat history of previous Q&A in this page (st.session_state["ask_history"]).

6. "✍️ Add new knowledge" section (Grow) — st.expander at the bottom:
   - text_area: e.g. "Lakshmi Chemicals' new billing contact is Ravi, ext. 214"
   - Submit -> api_client.add_fact(text, added_by="Anjali")
   - Success: st.success("Saved to memory").
   - If conflicts non-empty: st.warning listing each conflict:
     "Older fact: '<old>' (<old_source>) — newer fact now takes priority; history kept."

EDGE CASES
- Backend error -> friendly st.error.
- Spinner "Searching memory…" while waiting.
- Empty question -> ignore.
"""
