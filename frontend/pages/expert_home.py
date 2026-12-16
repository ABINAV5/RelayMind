"""
RelayMind — EXPERT workspace (role: expert = the senior person handing over knowledge).   SPEC ONLY.

The expert can EITHER be interviewed by RelayMind OR say whatever they want. Two tabs:

TAB 1 — "Guided interview" (RelayMind asks)
- Topic chooser: GET /knowledge/topics -> {"department", "topics": [{slug, label, hint, fact_count}]}
  Show chips: "Not covered yet" (fact_count == 0) first, then covered topics with counts.
  Option "Let RelayMind choose" (no topic: it asks successors' open questions first).
- Start / resume: POST /interview/start {"topic": <slug or null>}
  -> {session_id, session_number, question, covered_topics, gap_topics, open_gaps, resumed}
  Choosing another topic mid-session calls start again with the new topic: the waiting
  question is replaced (resumed=true, same session).
- Chat like the existing Interview page: answer box + 🎤 mic (components/mic_input.py),
  "Skip this question" (send "skip"), "End session".
  POST /interview/answer {"session_id", "answer"} -> saved facts (💾 chips), contradictions
  (warning box: Earlier: old (old_source) · Now: new), resolved_gaps (🎉 "You just answered
  <successor>'s question"), next_question.
  POST /interview/end -> summary.
- Side panel: "Your successors are waiting on:" open_gaps; covered / still-to-cover topics.

TAB 2 — "Share freely" (expert talks about anything)
- Big text area + 🎤 mic. Placeholder: "Anything your successor should know: a vendor's habit,
  a shortcut, who to call, a mistake to avoid…"
- POST /facts {"text"} (up to 4000 chars) -> {stored, message, facts[], topic, entity, conflicts[]}
  Show each extracted fact as a 💾 chip; conflicts as "This replaces: old (old_source)".

ALSO
- "My sessions": GET /interview/sessions -> session number, status, facts, dates.
- Errors: 403 = not an expert; 404 session not found; 409 ended/double submit; 503 show detail.
- Expect 3–5 s per interview turn, 4–8 s for "Share freely": spinners + disable inputs.
"""
