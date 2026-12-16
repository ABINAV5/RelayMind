"""
RelayMind — Register a new organisation (creates its first ADMIN).   SPEC ONLY: build this.

WHAT TO BUILD
-------------
1. Load department types: api_client.departments() -> GET /auth/departments (public).
   25 types grouped by "category" (Finance, People, Technology, Customers, Operations,
   Healthcare, Education, Governance). Show a grouped selectbox or category tabs; under the
   choice show its "description" and the first topics ("RelayMind will interview your experts
   on: Vendor quirks, Approval matrix, …").
2. Form fields:
   - Organisation name (2–200 chars)
   - What the organisation does (optional text, up to 1000 chars) -> "description"
   - Department type (slug from step 1) -> "department"
   - Your name -> "admin_name";  Work email -> "email"
   - Password + confirm (min 8 chars, letters AND numbers; check confirm matches locally)
3. Submit -> POST /auth/register
   201: same body as login -> store auth, go to Admin dashboard, toast "Organisation created".
   409: "An account with this email already exists. Please log in." (+ link to Login)
   422: show detail (weak password / invalid email / no department chosen).
4. Small print: "Your organisation's knowledge is private. Other organisations can never see it."
"""
