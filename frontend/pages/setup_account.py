import streamlit as st
import api_client as api
from components.auth_session import enter
from components.ui import heading, link

with st.container(key="login"):
    with st.form("setup_form", clear_on_submit=False):
        heading("Set up your account",
                "Your admin added your work email. Choose your own password to start.")
        email = st.text_input("Work email (the one your admin added)", max_chars=255)
        password = st.text_input("Choose a password", type="password", max_chars=200,
                                 help="At least 8 characters, with letters and numbers.")
        confirm = st.text_input("Confirm password", type="password", max_chars=200)
        if st.form_submit_button("Create my password", type="primary", width="stretch"):
            if not email.strip() or not password:
                st.error("Enter your work email and a password.")
            elif password != confirm:
                st.error("The passwords don't match.")
            else:
                try:
                    enter(api.activate(email, password))
                except api.BackendError as exc:
                    st.error(str(exc))
    st.caption("Not invited yet? Ask your organization's admin to add your email under Members.")
    link("login", "Already set up? Log in")
