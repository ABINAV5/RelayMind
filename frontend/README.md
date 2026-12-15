# RelayMind — Frontend (Streamlit)

This folder is owned by the frontend developer.

**Start with `BACKEND_STATUS.md`.** It shows which backend endpoints are live and which file to build next. The backend team keeps it up to date. Every file here contains a
comment block describing exactly what to build. Read them in this order:

1. `api_client.py`   — the backend API contract (build this first, with mock mode)
2. `app.py`          — entry point / home page
3. `components/`     — reusable pieces (chat, source card, memory toggle)
4. `pages/`          — the 3 screens: Interview, Ask, Knowledge Map

Run:  `pip install -r requirements.txt` then `streamlit run app.py`
Config comes from the shared `.env` in the project root (BACKEND_URL).

Rule: pages NEVER call `requests` directly — only through `api_client.py`.
