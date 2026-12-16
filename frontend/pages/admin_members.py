import streamlit as st
import api_client as api
from components.ui import heading

roles = ["expert", "successor", "admin"]
auth = st.session_state.auth
demo = auth["organization"]["is_demo"]
heading("Members", "Manage who can contribute to your team’s knowledge.")


def show_once(result):
    st.success("Share this temporary password privately with " + result["member"]["name"] +
               ". They must change it at first login. Copy it now, it won’t appear again.")
    st.code(result["temporary_password"], language=None)


if demo:
    st.info("Membership is read-only in the demo organization.")
else:
    with st.expander("Add a member", icon=":material/person_add:"):
        with st.form("add", clear_on_submit=True):
            name = st.text_input("Full name", max_chars=200)
            email = st.text_input("Email", max_chars=255)
            role = st.selectbox("Role", roles)
            job = st.text_input("Job title", max_chars=200)
            submitted = st.form_submit_button("Create member", type="primary")
        if submitted:
            show_once(api.add_member(name=name.strip(), email=email.strip(), role=role, job_title=job.strip()))

people = api.members()
selected = st.multiselect("Filter by role", roles, placeholder="All roles")
people = [p for p in people if not selected or p["role"] in selected]
if not people:
    st.info("No matching members.")
    st.stop()
st.dataframe([{"Name": p["name"], "Email": p["email"], "Role": p["role"], "Job title": p["job_title"],
               "Active": p["is_active"], "Password change due": p["must_change_password"],
               "Last login": p["last_login_at"] or "Never"} for p in people], hide_index=True, width="stretch")
if not demo:
    with st.container(border=True):
        p = st.selectbox("Manage member", people, format_func=lambda r:f"{r['name']} · {r['email']}")
        uid = p["id"]
        own = uid == auth["user"]["id"]
        with st.form("edit_" + uid):
            role = st.selectbox("Role", roles, index=roles.index(p["role"]), disabled=own)
            title = st.text_input("Job title", p["job_title"] or "", max_chars=200)
            if st.form_submit_button("Save changes"):
                api.update_member(uid, role=role, job_title=title.strip())
                st.rerun()
        if not own:
            action = "Deactivate" if p["is_active"] else "Reactivate"
            confirm = st.checkbox("Confirm account action for " + p["email"], key="confirm_"+uid)
            a,b = st.columns(2)
            if a.button("Reset password", disabled=not confirm):
                show_once(api.reset_member_password(uid))
            if b.button(action, disabled=not confirm):
                api.update_member(uid, is_active=not p["is_active"])
                st.rerun()
