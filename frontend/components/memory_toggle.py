"""
RelayMind — Memory ON/OFF toggle.

WHAT TO BUILD
-------------
memory_toggle(key: str = "use_memory") -> bool
    Render st.toggle("🧠 Use Hindsight memory", value=True, key=key) with a
    caption under it:
        ON  -> "Answers come from Suresh's captured knowledge, with sources."
        OFF -> "Plain AI answer — no company memory (for comparison)."
    Return the current boolean.

Make it visually prominent (it's the key demo control) — e.g. inside a
bordered st.container(border=True).
"""
