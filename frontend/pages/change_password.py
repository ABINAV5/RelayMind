import streamlit as st
import api_client as api
from components.auth_session import valid_password, enter

auth = st.session_state.auth
st.title("Change password")
st.caption(auth["user"]["email"])
if auth["user"]["must_change_password"]:
    st.info("Replace your temporary password before opening the workspace.")
with st.form("password", clear_on_submit=True):
    current = st.text_input("Current password", type="password", max_chars=200)
    pw = st.text_input("New password", type="password", max_chars=200)
    confirm = st.text_input("Confirm new password", type="password", max_chars=200)
    if st.form_submit_button("Save password", type="primary") and valid_password(pw, confirm):
        api.change_password(current, pw)
        enter({**auth, **api.me()}, "Password updated")
