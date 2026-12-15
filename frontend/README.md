# RelayMind frontend

Run from the frontend directory with Python 3.12. Keep the repository’s backend/data folder alongside frontend for the supplied interview transcripts and example questions.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m streamlit run app.py --server.address 127.0.0.1
```

The sidebar shows the connection to BACKEND_URL in the environment or root .env (default http://127.0.0.1:8000). Live mode uses GET /health, POST /ask, POST /facts and POST /interview/start, /interview/answer and /interview/end. Disable Demo mode and use Check connection after starting the backend. Interview responses are attributed to Suresh. Selecting Start or resume returns the pending question for unfinished sessions. The server owns its credentials. The role selector sets the display name for questions and notes and provides no authentication.

For an offline walkthrough, turn on **Demo mode** in the sidebar or set `$env:FRONTEND_MOCK='1'` before launch. Open Ask RelayMind, enable comparison and select the Lakshmi Chemicals question. Expand the session 4 source. Try the maternity leave question to create a demo gap, then open Knowledge map.

Demo answers use 20 fixed examples plus keyword matches against local notes. The generic comparison is scripted. The Knowledge map remains a sample preview in both modes until GET /knowledge/map is available. In demo mode only, interviews and updates use scripted prompts and conflict hints. The map counts one fact per sample answer or added note. Refreshing the browser clears local changes. Live Ask never reads demo notes.

Run `.\.venv\Scripts\python -m unittest` for UI and API contract tests. Check BACKEND_STATUS.md before connecting additional endpoints.
