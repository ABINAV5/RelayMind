import streamlit as st
import api_client as api
from components.ui import heading, link, rows

heading("My sessions", "Your interview history and captured facts")
link("expert", "Start or resume an interview")
sessions = api.my_sessions()
if sessions:
    with st.container(border=True):
        rows([(s["session_number"], s["status"].title(), s["started_at"][:10] + " – " +
               (s["ended_at"] or "Ongoing")[:10], f"{s['facts_stored']} facts") for s in sessions])
else:
    st.info("Your first interview will appear here.")
