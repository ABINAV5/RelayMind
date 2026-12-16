"""
RelayMind — Login page (default page when not logged in).   SPEC ONLY: build this.

WHAT TO BUILD
-------------
- Title "Log in to RelayMind" + tagline. Centered card, email + password (type="password").
- Submit -> api_client.login(email, password)  -> POST /auth/login
    200: store the response in st.session_state["auth"] (components/auth_session.py) and
         go to the role's home page. If user.must_change_password -> Change password page.
    401: "Invalid email or password."   429: "Too many failed attempts. Please wait 15 minutes."
- Links: "New organisation? Register" -> Register page; "Just exploring? Try the demo" -> Demo page.
- Keep the demo SEPARATE: no demo buttons or demo data on this page, only the link.
- Don't reveal whether an email exists (show the backend message as-is).
"""
