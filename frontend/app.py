from html import escape
from math import sin, exp
from base64 import b64encode
from pathlib import Path

import streamlit as st
import api_client as api

st.set_page_config(page_title="RelayMind", page_icon=":material/hub:", layout="wide")
st.html("<style>" + Path(__file__).with_name("style.css").read_text() + "</style>")


def signal():
    lines = []
    for i in range(30):
        points = []
        for x in range(0, 561, 5):
            y = 155 + (i-15)*3 + 98*sin(x/76 + i*.072)*exp(-((x-340)/215)**2)
            points.append(f"{x},{y:.1f}")
        lines.append(f'<polyline points="{" ".join(points)}" opacity="{.23+i*.012}"/>')
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 560 300" preserveAspectRatio="none" fill="none" stroke="#76f4cf" aria-hidden="true">'
            + "".join(lines) + '</svg>')
    return f'<img alt="" src="data:image/svg+xml;base64,{b64encode(svg.encode()).decode()}">'


def home():
    st.html(f"""<div class="hero">{signal()}<div class="kicker">Accounts payable &nbsp; / &nbsp; Handover</div>
    <strong>The expert leaves.<br><em>The knowledge stays.</em></strong>
    <small>Suresh is retiring after 12 years at Deccan Pharma in Hyderabad.
    Explore the decisions and exceptions he’s passing on to Anjali.</small></div>""")
    if not demo:
        st.caption("Team memory · Ask a question, share an update or continue an expert interview.")
    else:
        data = api.get_knowledge_map()
        st.caption("Demo snapshot  ·  Five recorded interviews and your notes in this tab")
        stats = st.container(key="stats")
        for col, (name, value) in zip(stats.columns(3), [
            ("Facts captured", data["total_facts"]), ("Interviews completed", data["sessions"]),
            ("Open knowledge gaps", len(data["gaps"]))]):
            col.metric(name, value)
    st.subheader("Handover workspace")
    for col, (title, body, page, label) in zip(st.columns(3), [
        ("Ask RelayMind", "Compare a general answer with one backed by Suresh’s original notes.", ask, "Ask a question"),
        ("Interview", "Record how Suresh handles exceptions and review conflicting information.", interview, "Open interview"),
        ("Knowledge map", "Browse vendors, systems and topics. See which questions are still open.", knowledge, "Explore map")]):
        with col.container(border=True):
            st.markdown(f":green-background[{page.icon}]")
            st.subheader(title)
            st.write(body)
            st.page_link(page, label=label, icon=":material/arrow_forward:")


overview = st.Page(home, title="Overview", icon=":material/space_dashboard:", default=True)
ask = st.Page("pages/2_Ask.py", title="Ask RelayMind", icon=":material/forum:", url_path="ask")
interview = st.Page("pages/1_Interview.py", title="Interview", icon=":material/mic:", url_path="interview")
knowledge = st.Page("pages/3_Knowledge_Map.py", title="Knowledge map · Preview", icon=":material/hub:", url_path="map")
pages = [overview, ask, interview, knowledge]
current = st.navigation(pages, position="hidden")
with st.sidebar:
    st.html("""<div class="brand"><div class="mark"><b>R</b></div>RelayMind</div>""")
    st.caption("The expert leaves. The knowledge stays.")
    st.html('<div class="kicker">Workspace</div>')
    for page in pages:
        st.page_link(page)
    st.divider()
    st.selectbox("Viewing as", ["Anjali · Successor", "Suresh · Expert", "Admin"], key="role")
    demo = st.toggle("Demo mode", value=api.MOCK, key="demo", help="Use sample answers without contacting the server.")
    st.session_state.offline = False
    if demo:
        st.caption("Sample answers · No live requests")
    else:
        try:
            h = api.health()
            if h["status"] == "ok":
                st.success("Connected")
            else:
                st.warning("Degraded · " + ", ".join(k for k in ("memory", "llm", "database") if h.get(k) == "error"))
            st.caption(h["memory_bank"])
        except api.BackendError as exc:
            st.session_state.offline = True
            st.error("Backend offline")
            st.caption(str(exc) + " Try demo mode.")
        if st.button("Check connection", icon=":material/refresh:"):
            api.live_health.clear()
            st.rerun()

st.html(f'<div class="kicker">Deccan Pharma &nbsp; / &nbsp; {escape(current.title)} &nbsp; · &nbsp; {escape(st.session_state.role.split()[0])}</div>')
try:
    current.run()
except api.BackendError as exc:
    st.error(str(exc))
