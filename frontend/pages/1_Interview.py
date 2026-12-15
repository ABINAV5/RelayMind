"""
RelayMind — Interview Mode (Capture). Used by the EXPERT (Suresh).

WHAT TO BUILD
-------------
A chat screen where the Interviewer agent interviews the expert, one session
at a time. Every answer is stored in Hindsight memory by the backend.

LAYOUT
- Title: "🎤 Interview Mode — Capturing Suresh's knowledge"
- Left (main, ~70%): chat (use components/chat.py).
- Right (~30%): "Session panel":
    * Current session number (e.g. "Session 4")
    * Facts stored this session (live counter + list, newest first)
    * Covered topics (green chips) and Gap topics (orange chips: "not yet covered")
    * Contradiction alerts (see below)

FLOW
1. "Start new session" button -> api_client.start_interview("Suresh").
   Save session_id + session_number in st.session_state. Show the first
   question as an assistant chat message.
2. Expert types an answer in st.chat_input -> api_client.send_answer(...).
   Show a spinner "Saving to memory…" (can take a few seconds).
3. After response:
    - Append the expert's answer + the agent's next_question to the chat.
    - Show each stored fact as a small toast / chip "💾 Saved: …".
    - If contradictions is non-empty: show st.warning box:
      "⚠️ Earlier you said '<old>' (<old_source>), now '<new>'. Which is correct?"
      The agent's next question will also ask this — just highlight it visually.
    - Update gap topics.
4. "End session" button -> api_client.end_interview(session_id); show summary
   and facts_stored count; clear session_id from state.

STATE (st.session_state)
- interview_session_id, interview_session_number, interview_messages (list of
  {"role": "assistant"/"user", "content": str}), stored_facts, gap_topics,
  contradictions.

EDGE CASES
- Backend error -> st.error with friendly text, keep the chat history.
- Empty answer -> don't send.
- Disable input while waiting for a response.
"""
