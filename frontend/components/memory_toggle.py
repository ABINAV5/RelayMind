import streamlit as st


def memory_toggle(key="use_memory"):
    active = st.toggle("Use Hindsight memory", value=True, key=key, disabled=st.session_state.get("compare", False))
    st.caption("Use team notes and show sources." if active else "General answers without team notes.")
    return active
