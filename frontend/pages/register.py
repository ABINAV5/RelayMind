import streamlit as st
import api_client as api
from components.auth_session import enter, valid_password
from components.ui import heading, link

with st.container(key="register", border=True):
    heading("Create your workspace", "Your team’s knowledge stays private to your organization.")
    link("login", "Already registered? Log in")
    options = api.departments()
    group = st.selectbox("Department category", sorted({d["category"] for d in options}))
    dept = st.selectbox("Department", [d for d in options if d["category"] == group],
                        format_func=lambda d:d["label"])
    st.caption(dept["description"])
    st.info("Interview topics include " + ", ".join(dept["topics"][:4]))
    with st.form("registration", border=False, clear_on_submit=True):
        org = st.text_input("Organization name", max_chars=200)
        desc = st.text_area("What does your organization do? (optional)", max_chars=1000)
        name = st.text_input("Your name", max_chars=200)
        email = st.text_input("Work email", max_chars=255)
        pw = st.text_input("Password", type="password", max_chars=200, help="8+ characters, letters and numbers")
        confirm = st.text_input("Confirm password", type="password", max_chars=200)
        if st.form_submit_button("Register as admin", type="primary", width="stretch"):
            if min(len(name.strip()),len(org.strip())) < 2 or "@" not in email:
                st.error("Check your organization, name and email.")
            elif valid_password(pw, confirm):
                with st.spinner("Creating your workspace…"):
                    enter(api.register(organization_name=org.strip(), department=dept["slug"],
                          description=desc.strip(), admin_name=name.strip(), email=email.strip(), password=pw),
                          "Organization created")
