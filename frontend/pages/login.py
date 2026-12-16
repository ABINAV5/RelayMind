import streamlit as st
import api_client as api
from components.auth_session import enter
from components.ui import heading, link

with st.container(key="login"):
    st.html('<div class="banner"><strong>The expert leaves.<br><em>The knowledge stays.</em></strong><small>RelayMind · Your team’s handover workspace</small></div>')
    with st.form("login_form", clear_on_submit=True):
        heading("Log in to RelayMind", "Use your organization’s work email.")
        email = st.text_input("Work email", max_chars=255)
        password = st.text_input("Password", type="password", max_chars=200)
        if st.form_submit_button("Log in", type="primary", width="stretch"):
            if email.strip() and password:
                enter(api.login(email, password))
            else:
                st.error("Enter your work email and password.")
    link("setup", "First time here? Set up your account")
    link("register", "Register a new organization")
    link("demo", "Explore the demo")
