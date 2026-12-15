"""
RelayMind — Source attribution card.

WHAT TO BUILD
-------------
render_sources(sources: list[dict]) -> None
    Each source dict: {"person": str, "session": int | None, "date": str, "excerpt": str}
    (session is None for facts added later by the successor via "Add knowledge").

    For each source show a compact card:
        📎 Suresh · Session 4 · 20 Nov 2026
    with the excerpt inside an st.expander("View original note").
    If session is None show "Added by <person>" instead of "Session N".

    If sources is empty, render nothing.

Every answer shown with memory ON must display its sources — this is a
project rule (trust + judging criteria).
"""
