"""Login state: kept in session_state and remembered across page refreshes.

Streamlit forgets session_state when the page is refreshed, so after login the token is
also stored in a browser cookie (this site only, SameSite=Strict, expires with the token).
On a refresh `restore()` reads the cookie, checks the token with GET /auth/me and restores
the session. Logging out deletes the cookie. The password is never stored.
"""

import logging

import streamlit as st

import api_client as api

COOKIE = "relaymind_session"

_cookie = st.components.v2.component(
    "relay_cookie",
    html="<span></span>",
    js="""export default function(component) {
      const {data} = component;
      const secure = location.protocol === 'https:' ? '; Secure' : '';
      if (data.action === 'set') {
        document.cookie = `${data.name}=${encodeURIComponent(data.value)}; Max-Age=${data.max_age}; Path=/; SameSite=Strict${secure}`;
      } else if (data.action === 'clear') {
        document.cookie = `${data.name}=; Max-Age=0; Path=/; SameSite=Strict${secure}`;
      }
    }""",
)


def reset(message=""):
    dark = st.session_state.get("dark", False)
    st.session_state.clear()
    st.session_state.theme_pref = dark
    st.session_state.notice = message
    st.session_state.home = True


def enter(auth, message=""):
    reset(message)
    st.session_state.auth = auth
    st.session_state.restore_done = True
    st.rerun()


def logout(message=""):
    reset(message)
    st.session_state.forget_cookie = True  # delete the remembered login
    st.session_state.restore_done = True
    st.rerun()


def restore():
    """After a refresh: log back in from the cookie, if its token is still valid (once per session)."""
    s = st.session_state
    if "auth" in s or s.get("restore_done"):
        return
    s.restore_done = True
    token = st.context.cookies.get(COOKIE)
    if not token:
        return
    try:
        me = api.request("/auth/me", token=token)
    except api.BackendError:
        s.forget_cookie = True  # expired or revoked: forget it
        return
    s.auth = {**me, "access_token": token, "token_type": "bearer"}


def sync_cookie():
    """Write or delete the cookie so it matches the current login (call on every run)."""
    s = st.session_state
    auth = s.get("auth")
    token = auth.get("access_token") if auth else None
    try:
        if isinstance(token, str) and not auth.get("offline"):
            s.pop("forget_cookie", None)
            _cookie(key="cookie_sync", data={"action": "set", "name": COOKIE, "value": token,
                                             "max_age": int(auth.get("expires_in", 43200))})
        elif s.get("forget_cookie"):
            _cookie(key="cookie_sync", data={"action": "clear", "name": COOKIE})
    except Exception:  # remembering the login is a convenience; it must never break a page
        logging.getLogger(__name__).warning("Could not update the login cookie", exc_info=True)


def valid_password(password, confirmation):
    if password != confirmation:
        st.error("Passwords do not match.")
    elif len(password) < 8:
        st.error("Use at least eight characters.")
    else:
        return True
    return False
