"""
RelayMind — ADMIN: manage members (role: admin).   SPEC ONLY: build this.

WHAT TO BUILD
-------------
1. Members table: GET /org/members -> name, email, role, job title, active, last login,
   "must change password". Filter by role.
2. "Add member" form: name, email, role (expert = senior person who shares knowledge;
   successor = new joiner who asks; admin), job title (optional)
   -> POST /org/members  -> 201 {"member": {...}, "temporary_password": "Rm-..."}
   SHOW THE TEMPORARY PASSWORD ONCE in a highlighted box with a copy button:
   "Share this with <name>. They must change it at first login. It won't be shown again."
   409: email already used.  403: demo organisation can't be changed.
3. Row actions:
   - "Reset password" -> POST /org/members/{id}/reset-password -> show the new temporary password once.
   - "Change role" / "Edit job title" -> PATCH /org/members/{id} {"role" | "job_title"}
   - "Deactivate" / "Reactivate" -> PATCH /org/members/{id} {"is_active": false|true}
     (confirm dialog; their login stops working immediately). The admin can't deactivate themself (400).
"""
