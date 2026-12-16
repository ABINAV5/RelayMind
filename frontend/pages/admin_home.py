"""
RelayMind — ADMIN dashboard (role: admin).   SPEC ONLY: build this.

WHAT TO BUILD
-------------
1. Organisation card: api_client.org() -> GET /org
   name, description, department, members per role ({"admin": n, "expert": n, "successor": n}),
   interview sessions so far. "Edit" (not for demo org) -> PATCH /org {"name", "description"}.
2. Knowledge health (reuse the Knowledge map data, GET /knowledge/map):
   facts captured, topics still empty (gap_topics), open questions from successors (gaps),
   recently changed facts (conflicts). Call to action: "Ask your experts to cover: …".
3. Quick links: Members, Knowledge map.
4. Empty state for a brand-new organisation: a 3-step checklist
   ① Add your experts  ② Add successors  ③ Experts start their first interview.
"""
