from datetime import date

import streamlit as st


def render_sources(sources):
    for source in sources:
        n = source["session"]
        person = source["person"]
        label = f"{person} · Session {n}" if n is not None else f"Added by {person}"
        if source.get("date"):
            label += " · " + date.fromisoformat(source["date"][:10]).strftime("%d %b %Y")
        with st.expander(label, icon=":material/description:"):
            st.text(source["excerpt"])
