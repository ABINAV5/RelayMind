import streamlit as st
import api_client as api
from components.auth_session import enter
from components.ui import heading

local = st.toggle("Offline demo", value=st.session_state.get("unavailable", False),
                  help="Backup without internet: a scripted Accounts Payable example (Suresh and Anjali).")
if local:
    heading("Explore the demo", "Offline sample · Accounts payable")
    st.write("Offline backup: Suresh is retiring from Accounts Payable; Anjali takes over. Scripted answers only.")
    st.caption("Sample data only. Changes disappear on logout.")
    names = {"expert": "Suresh", "successor": "Anjali", "admin": "Admin"}
    lines = {"expert": "What causes an invoice rejection?", "successor": "Which HSN code should I use?"}
else:
    heading("Explore the demo", "Nimbus Software · IT support")
    st.write("After 10 years, Ravi, the IT lead, is leaving. Help Neha take over his work, "
             "from VPN problems to backups and outages.")
    st.caption("Shared demo workspace. Use fictional information only.")
    names = {"expert": "Ravi", "successor": "Neha", "admin": "Priya"}
    lines = {"expert": "Why does the VPN keep dropping?", "successor": "Who do I call when the internet is down?"}
roles = [
    ("expert", names["expert"], "Pass on knowledge", "Guided interview", lines["expert"], "Share a tip", ""),
    ("successor", names["successor"], "Ask the team", "Ask with memory", lines["successor"], "View original source", "blue"),
    ("admin", names["admin"], "Review the team", "Organization overview", "Experts and successors", "Read-only members", "gold")]
for col, (role, name, label, title, line, hint, color) in zip(st.columns(3), roles):
    with col.container(border=True):
        st.html(f'<div class="preview {color}"><article>{title}<div>{line}</div><div>✓ {hint}</div></article></div>')
        st.subheader(label)
        st.caption(name + " · " + role.title() if role != "admin" else name + " · Admin · Read-only")
        if st.button("Enter as " + name, key=role, type="primary", width="stretch"):
            enter(api.demo_login(role, local))
st.link_button("Presenter guide", "https://github.com/ABINAV5/RelayMind/blob/main/docs/DEMO_SCRIPT.md")
