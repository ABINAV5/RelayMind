"""
RelayMind — Login state + role-based navigation (shared by every page).   SPEC ONLY: build this.

WHAT TO BUILD
-------------
Keep the logged-in user in st.session_state and send the token with EVERY request.

1. State (st.session_state["auth"]):
   {"token": str, "user": {...}, "organization": {...}, "department": {...}}
   = the JSON returned by POST /auth/login, /auth/register or /auth/demo-login
   (see BACKEND_STATUS.md -> "v2 contract"). Clear it on logout or on any 401.

2. api_client changes (in api_client.py):
   - Add header  Authorization: Bearer <token>  to every request when logged in.
   - On HTTP 401: clear st.session_state["auth"], show "Please log in again." and
     switch to the Login page (st.switch_page).
   - On 403: show detail ("This action is for: …") — the page is not for this role.
   - New functions (one per endpoint): login, register, demo_login, me, change_password,
     departments, org, update_org, members, add_member, reset_member_password, update_member,
     topics, suggestions, my_sessions, and start_interview(topic=None).

3. Navigation (in app.py) with st.navigation, built from the role:
   - NOT logged in  -> Login (default), Register, Try the demo
   - must_change_password == true -> ONLY Change password (force it first)
   - admin     -> Admin dashboard, Members, Knowledge map, Ask (optional), Account
   - expert    -> Expert workspace (interview + share freely), My sessions, Knowledge map, Account
   - successor -> Successor workspace (ask + suggestions + add update), Knowledge map, Account
   Remove the old "Viewing as" role selector: the role now comes from the login.

4. Sidebar: organisation name, department label, user name + role badge,
   "Demo organisation" badge when organization.is_demo, Logout button, backend status.

5. Header kicker: "<organization.name> / <page> · <user.name>" (no hard-coded "Deccan Pharma").

SECURITY NOTES
- Never store the password; only the token, in session_state (not in URL query params).
- Don't decide permissions in the frontend only: the backend enforces roles and
  organisation isolation. Hiding pages is for UX.
"""
