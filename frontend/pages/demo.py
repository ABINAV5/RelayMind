"""
RelayMind — Try the demo (kept APART from real organisations).   SPEC ONLY: build this.

WHAT TO BUILD
-------------
A landing page that explains the demo story and logs in with ONE click, no password:

- Story card: "Deccan Pharma (demo company). Suresh, Accounts Payable, 12 years, is retiring.
  Anjali has taken over. Pick a role to explore."
- Three big buttons -> api_client.demo_login(role) -> POST /auth/demo-login {"role": ...}
    🛡 Admin (read-only demo)   🎤 Suresh · Expert   🙋 Anjali · Successor
  200: store auth exactly like a normal login and go to that role's home page.
  404: "The demo is not available right now."
- Show a "DEMO" badge in the sidebar while logged in to the demo (organization.is_demo).
- Suggested script for presenters: link to docs/DEMO_SCRIPT.md.
- Offline fallback: keep the existing "Demo mode" toggle (sample data, no backend) available
  ONLY on this page, for when the venue has no internet.
- Notes: the demo organisation's members can't be changed (admin actions return 403), and
  real organisations never see demo data.
"""
