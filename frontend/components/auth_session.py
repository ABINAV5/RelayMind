import streamlit as st


def reset(message=""):
    dark = st.session_state.get("dark", False)
    st.session_state.clear()
    st.session_state.theme_pref = dark
    st.session_state.notice = message
    st.session_state.home = True


def enter(auth, message=""):
    reset(message)
    st.session_state.auth = auth
    st.rerun()


def logout(message=""):
    reset(message)
    st.rerun()


def valid_password(password, confirmation):
    if password != confirmation:
        st.error("Passwords do not match.")
    elif len(password) < 8 or not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        st.error("Use at least eight characters including a letter and a number.")
    else:
        return True
    return False
