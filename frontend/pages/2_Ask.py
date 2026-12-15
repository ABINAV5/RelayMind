from concurrent.futures import ThreadPoolExecutor, as_completed

import streamlit as st

import api_client as api
from components.memory_toggle import memory_toggle
from components.source_card import render_sources

state = st.session_state
demo = state.demo
history = state.setdefault("demo_history" if demo else "ask_history", [])


def show(result):
    if "error" in result:
        st.error(result["error"])
        return
    if result["use_memory"] and not result["known"]:
        st.info("I don’t know. Logged as a knowledge gap" + (" in this demo." if demo else "."))
        return
    confidence = result["confidence"]
    color = {"high": "green", "medium": "orange", "low": "red"}.get(confidence, "gray")
    st.markdown(f":{color}-background[{confidence.capitalize()} confidence]")
    st.write(result["answer"])
    if result["use_memory"]:
        if result["sources"]:
            st.caption("ORIGINAL NOTES")
            render_sources(result["sources"])
        else:
            st.warning("No source was returned. Verify this answer with the team.")
    else:
        st.caption("General answer · No team memory used")


def display(q, modes, results, fresh=False):
    st.subheader(q)
    slots = {}
    for col, mode in zip(st.columns(len(modes)), modes):
        key = ("memory" if mode else "generic") if fresh else None
        with col.container(border=True, key=key):
            st.markdown("**With Hindsight memory**" if mode else "**Without memory**")
            slots[mode] = st.empty()
            if mode in results:
                with slots[mode].container():
                    show(results[mode])
            else:
                slots[mode].caption("Searching Suresh’s knowledge…" if mode else "Preparing general answer…")
    return slots


st.title("Ask RelayMind")
st.caption("Demo · Choose a sample question or search your own notes." if demo else
           "Ask about accounts payable and trace answers back to the original interview.")
with st.container(border=True):
    left, right = st.columns(2)
    compare = right.toggle("Compare side by side", key="compare")
    right.caption("Send the same question with and without memory.")
    with left:
        memory = memory_toggle()
    with st.form("ask", border=False, clear_on_submit=True):
        entry, action = st.columns([5, 1], vertical_alignment="bottom")
        q = entry.text_input("Question", placeholder="Ask about a vendor, deadline or approval…",
                             label_visibility="collapsed", max_chars=1000)
        submit = action.form_submit_button("Ask", type="primary", icon=":material/arrow_upward:", width="stretch")
question = q.strip() if submit else ""
if submit and len(question) < 3:
    st.warning("Enter at least three characters.")
    question = ""

with st.expander("Suggested questions · 20", expanded=not history and not question):
    options = [item["question"] for item in api.QUESTIONS]
    picks = [0, 2, 13]
    for col, i in zip(st.columns(3), picks):
        if col.button(options[i], width="stretch"):
            question = options[i]
    field, button = st.columns([5, 1], vertical_alignment="bottom")
    choice = field.selectbox("Browse all questions", options, index=None, placeholder="Search 20 examples…")
    if button.button("Try it", disabled=not choice, width="stretch"):
        question = choice

if question and state.offline:
    st.error("Check the backend connection or enable Demo mode in the sidebar. Your question was not sent.")
    question = ""
if question:
    modes = [False, True] if compare else [memory]
    results = {}
    slots = display(question, modes, results, True)
    person = state.role.split()[0]
    with st.spinner("Searching Suresh’s knowledge…" if True in modes else "Preparing an answer…"):
        if demo:
            results.update({m: api.ask(question, m, person) for m in modes})
            for m in modes:
                with slots[m].container():
                    show(results[m])
        else:
            with ThreadPoolExecutor(max_workers=2) as pool:
                tasks = {pool.submit(api.ask, question, m, person, demo=False): m for m in modes}
                for task in as_completed(tasks):
                    m = tasks[task]
                    try:
                        results[m] = task.result()
                    except api.BackendError as exc:
                        results[m] = {"error": str(exc)}
                    with slots[m].container():
                        show(results[m])
    history.insert(0, (question, modes, results))
elif history:
    display(*history[0], fresh=True)

author = state.role.split()[0]
prefix = f"note_{demo}_{author}"
with st.expander("Add new knowledge" + (" · Demo" if demo else ""), icon=":material/add_circle:"):
    st.caption("Saved in this tab only." if demo else f"Share an update with the team as {author}.")
    draft = prefix + "_draft"
    if state.pop(prefix + "_clear", False):
        state[draft] = ""
    pending = state.pop(prefix + "_pending", None)
    with st.form(prefix, border=False):
        note = st.text_area("What changed?", key=draft, max_chars=2000,
                            placeholder="Lakshmi Chemicals’ new billing contact is Ravi, extension 214.")
        if st.form_submit_button("Save demo note" if demo else "Save to memory",
                                 disabled=state.offline or bool(pending), type="primary"):
            state[prefix + "_pending"] = note.strip() or " "
            state.pop(prefix + "_result", None)
            st.rerun()
    if pending:
        try:
            with st.spinner("Checking and saving…"):
                saved = api.add_fact(pending, author)
            state[prefix + "_result"] = saved
            state[prefix + "_clear"] = saved["stored"]
        except api.BackendError as exc:
            state[prefix + "_result"] = {"error": str(exc)}
        st.rerun()
    saved = state.get(prefix + "_result")
    if saved and "error" in saved:
        st.error(saved["error"])
    elif saved:
        (st.success if saved["stored"] else st.info)(saved["message"])
        if saved["fact"]:
            st.text(saved["fact"])
            st.caption(" · ".join(filter(None, [author, saved["topic"], saved["entity"]])))
        for item in saved["conflicts"]:
            st.warning(f"Replaces {item['old']} ({item['old_source']}) → {item['resolution']}")
if history:
    if len(history) > 1:
        st.subheader("Previous questions")
        for n, turn in enumerate(history[1:], 1):
            with st.expander(f"{n}. {turn[0]}"):
                display(*turn)
    if st.button("Clear history"):
        history.clear()
        st.rerun()
