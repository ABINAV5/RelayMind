"""
RelayMind — Streamlit entry point (Home page).

WHAT TO BUILD
-------------
Run with:  streamlit run app.py
Streamlit auto-discovers the files in pages/ and shows them in the sidebar.

1. Page config
   - st.set_page_config(page_title="RelayMind — Knowledge Keeper", page_icon="🧠", layout="wide")

2. Load settings
   - Load the shared ../.env with python-dotenv (path: project root, one level up).
   - Read BACKEND_URL (default "http://127.0.0.1:8000").

3. Sidebar (shared look on every page — put it in a small helper you can reuse)
   - App name + tagline: "The expert leaves. The knowledge stays."
   - Backend status dot: call api_client.health(); green "Connected" / red "Backend offline".
   - Show memory bank name returned by health() (e.g. "accounts-team").
   - Role selector stored in st.session_state["role"]:
       "Expert (Suresh)" or "Successor (Anjali)".
     Interview page is for the Expert, Ask page is for the Successor.

4. Home page body
   - Hero: title, tagline, 2–3 line problem statement
     (experienced employees leave, tribal knowledge is lost).
   - 3 cards in columns explaining the flow:
       🎤 Capture  -> Interview the expert over several sessions
       💬 Answer   -> Successor asks, gets sourced answers
       ✍️ Grow     -> Successor adds new facts; conflicts are flagged
   - Quick stats row (st.metric) from api_client.get_knowledge_map():
       facts stored, interview sessions done, open knowledge gaps.
   - Buttons that link to the pages (st.page_link) — "Start interview", "Ask a question".

5. Demo context box (st.info): Company = pharma company in Hyderabad,
   Expert = Suresh (Accounts Payable, 12 yrs, retiring), Successor = Anjali.

UX NOTES
- Clean, professional (this is a business tool, not a toy). Use consistent icons.
- If the backend is offline, show a friendly message, never a Python traceback.
"""
