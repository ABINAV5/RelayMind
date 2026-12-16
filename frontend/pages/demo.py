import streamlit as st
import api_client as api
from components.auth_session import enter
from components.ui import heading

heading("Explore the demo", "Deccan Pharma · Accounts payable")
st.write("After 12 years, Suresh is retiring. Help Anjali take over his work, from invoice checks to payment deadlines.")
local = st.toggle("Offline demo", value=st.session_state.get("unavailable", False))
st.caption("Sample data only. Changes disappear on logout." if local else
           "Shared demo workspace. Use fictional information only.")
roles = [
    ("expert", "Suresh", "Pass on knowledge", "Guided interview", "What causes an invoice rejection?", "Share a tip", ""),
    ("successor", "Anjali", "Ask the team", "Ask with memory", "Which HSN code should I use?", "View original source", "blue"),
    ("admin", "Admin", "Review the team", "Organization overview", "Experts and successors", "Read-only members", "gold")]
for col, (role, name, label, title, line, hint, color) in zip(st.columns(3), roles):
    with col.container(border=True):
        st.html(f'<div class="preview {color}"><article>{title}<div>{line}</div><div>✓ {hint}</div></article></div>')
        st.subheader(label)
        st.caption(name + " · " + role.title() if role != "admin" else "Admin · Read-only")
        if st.button("Enter as " + name, key=role, type="primary", width="stretch"):
            enter(api.demo_login(role, local))
st.link_button("Presenter guide", "https://github.com/ABINAV5/RelayMind/blob/main/docs/DEMO_SCRIPT.md")
