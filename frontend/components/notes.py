import streamlit as st
import api_client as api
from components.mic_input import editor


def share(key):
    state = st.session_state
    job = state.pop("submit_"+key, None)
    text = editor(key, "What should your team know?", "Share a shortcut, exception or recent change…")
    if st.button("Save to memory", key="save_"+key, type="primary", disabled=bool(job)):
        if len(text) < 5:
            st.warning("Enter at least five characters.")
        else:
            state["submit_"+key] = text
            state.pop("result_"+key, None)
            st.rerun()
    if job:
        try:
            with st.spinner("Checking and saving…"):
                result = api.add_fact(job)
        except api.BackendError as exc:
            if exc.status == 401:
                raise
            result = {"error": str(exc)}
        state["result_"+key] = result
        state["clear_"+key] = result.get("stored", False)
        st.rerun()
    result = state.get("result_"+key)
    if result and "error" in result:
        st.error(result["error"])
    elif result:
        (st.success if result["stored"] else st.info)(result["message"])
        for fact in result.get("facts") or [result.get("fact")]:
            if fact:
                st.text("✓ " + fact)
        for c in result["conflicts"]:
            st.warning(f"Replaces {c['old']} ({c['old_source']}) · {c['resolution']}")
