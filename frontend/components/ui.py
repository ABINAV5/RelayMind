from html import escape
import streamlit as st
import api_client as api


def esc(value):
    return escape(str(value))


TITLES = {"dr", "dr.", "mr", "mr.", "mrs", "mrs.", "ms", "ms.", "prof", "prof."}


def first_name(name):
    """First name for greetings, skipping titles ("Dr. Ramesh" -> "Ramesh")."""
    parts = name.split()
    while len(parts) > 1 and parts[0].lower() in TITLES:
        parts = parts[1:]
    return parts[0] if parts else name


def heading(title, subtitle):
    st.title(title, anchor=False)
    st.caption(subtitle)


def tiles(items):
    cards = "".join(f'<div class="tile"><span><i>{icon}</i>{esc(label)}</span>'
                    f'<strong>{esc(value)}</strong><small>{esc(note)}</small></div>'
                    for icon, (label, value, note) in zip("▤◈✓◷", items))
    st.html(f'<div class="tiles">{cards}</div>')


def rows(items):
    html = "".join(f'<div class="row"><div class="badge">{esc(icon)}</div><div>'
                   f'<strong>{esc(title)}</strong><div class="muted">{esc(note)}</div></div>'
                   f'<div class="count">{esc(tag)}</div></div>' for icon, title, note, tag in items)
    if html:
        st.html("<section>" + html + "</section>")


def link(name, label=None):
    st.page_link(st.session_state.routes[name], label=label)


def changes(data):
    if data.get("conflicts"):
        with st.container(border=True):
            st.subheader("Recently updated facts")
            for c in data["conflicts"]:
                with st.expander(c["new"]):
                    st.text(c["new_source"])
                    st.write("Earlier", c["old"])
                    st.caption(c["old_source"])
                    if c["resolution"]:
                        st.write(c["resolution"])


def dashboard():
    user = st.session_state.auth["user"]
    role = user["role"]
    left, right = st.columns([2, 1], vertical_alignment="center")
    with left:
        heading("Welcome, " + first_name(user["name"]), "Here’s what your team has captured so far.")
    with right:
        dest = "expert" if role == "expert" else "ask"
        if st.button("Start interview" if dest == "expert" else "Ask a question",
                     icon=":material/arrow_forward:", type="primary", width="stretch"):
            st.switch_page(st.session_state.routes[dest])
    with st.spinner("Loading team knowledge…"):
        data = api.get_knowledge_map()
    topics = data["topics"]
    missing = data.get("gap_topics", [])
    gaps = data["gaps"]
    tiles([("Facts captured", data["total_facts"], "In team memory"),
           ("Interviews", data["sessions"], "Expert sessions"),
           ("Topics covered", sum(t["fact_count"] > 0 for t in topics), f"{len(missing)} still to cover"),
           ("Open questions", len(gaps), "Waiting for an expert")])
    if gaps:
        st.warning(f"Next up · {gaps[0]['question']}")
    with st.container(border=True):
        st.subheader("Knowledge by topic")
        rows([(str(i+1), t["topic"], " · ".join(t["entities"][:3]) or "No linked entities",
               f"{t['fact_count']} facts") for i,t in enumerate(topics[:5])])
        if not topics:
            st.caption("Your first interview will start building this view.")
        link("map", "Explore knowledge map")
    changes(data)
    return data
