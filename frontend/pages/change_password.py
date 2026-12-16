"""
RelayMind — Change password (forced on first login with a temporary password).   SPEC ONLY.

WHAT TO BUILD
-------------
- Shown automatically when auth.user.must_change_password is true (no other page reachable).
- Fields: current (temporary) password, new password, confirm new password.
- Submit -> POST /auth/change-password {"current_password", "new_password"}
    204: refresh api_client.me() (must_change_password becomes false), toast "Password updated",
         go to the role's home page.
    401: "Your current password is incorrect."   422: show detail (password rules)
    400: demo accounts have no password (hide this page for demo users).
- Also reachable from an "Account" page for everyone (optional).
"""
