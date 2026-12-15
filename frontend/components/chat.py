"""
RelayMind — Chat component.

WHAT TO BUILD
-------------
render_chat(messages: list[dict]) -> None
    Render a list of {"role": "assistant" | "user", "content": str} using
    st.chat_message. Assistant avatar "🧠", user avatar "👤".
    Used by pages/1_Interview.py (and optionally pages/2_Ask.py).

Optional helper:
add_message(state_key: str, role: str, content: str) -> None
    Append a message to st.session_state[state_key] (create the list if missing).
"""
