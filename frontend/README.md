# RelayMind V2 frontend

Run from the frontend directory using Python 3.12 and Streamlit 1.52.2.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m streamlit run app.py --server.address 127.0.0.1
```

Open the root URL printed by Streamlit. Set BACKEND_URL in the process environment or project-root .env to point to the V2 FastAPI service. The default is http://127.0.0.1:8000. Start the service separately. API credentials for the AI and memory providers belong on the server.

## Workspaces

- Register a new organization and select its department, or sign in with an existing account. Invited members choose their own password on **Set up your account**.
- Admins manage members and organization settings. Admins invite members by email; no passwords are generated or shared.
- Experts can start or resume interviews, switch topics, skip questions, review their sessions and share notes.
- All roles can ask questions, compare answers, submit updates and explore the knowledge map. Successors can see their own open questions.
- Voice input supports English (India), Hindi, Telugu and Tamil on compatible browsers. Use localhost or HTTPS. The browser may use an online speech service. Review transcripts before submitting.

Use **Try the demo** for the separate Deccan Pharma organization. The offline switch on that page uses sample files from the repository’s backend/data directory. Offline examples use scripted answers, simple note matching and simulated interviews. Offline changes disappear on logout or browser reload.

Protected calls require the login token. Session data, including cached knowledge, is cleared on logout. The app does not require anonymous backend access. Verify deployment with DEMO_ANONYMOUS disabled. The server enforces permissions.

Run `.\.venv\Scripts\python -m unittest` from this directory for offline UI and simulated HTTP tests. Check BACKEND_STATUS.md before changing contracts.
