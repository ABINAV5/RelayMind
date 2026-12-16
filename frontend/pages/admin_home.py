import streamlit as st
import api_client as api
from components.ui import dashboard, link, rows

org = api.org()
counts = org["members"]
data = dashboard()
with st.container(border=True):
    st.subheader(org["name"])
    st.caption(org.get("description") or st.session_state.auth["department"]["label"])
    rows([(role[0].upper(), role.title()+"s", "Team members", n) for role,n in counts.items()])
    link("members", "Manage members")
    if not st.session_state.auth["organization"]["is_demo"]:
        with st.expander("Edit organization"):
            with st.form("edit"):
                name = st.text_input("Name", org["name"], max_chars=200)
                desc = st.text_area("Description", org.get("description") or "", max_chars=1000)
                if st.form_submit_button("Save changes"):
                    updated = api.update_org(name.strip(), desc.strip())
                    st.session_state.auth["organization"].update(name=updated["name"], description=updated["description"])
                    st.rerun()
if not data["total_facts"]:
    st.subheader("Get started")
    for task,done in [("Add experts", counts["expert"]), ("Invite successors", counts["successor"]),
                      ("Complete the first interview", org["interview_sessions"])]:
        st.write(("✓ " if done else "○ ") + task)
elif data.get("gap_topics"):
    st.info("Ask your experts to cover " + ", ".join(data["gap_topics"][:5]) + ".")
