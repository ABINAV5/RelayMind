import streamlit as st
import api_client as api
from components.ui import heading
from components.notes import share
from components.mic_input import editor
from components.chat import render_chat

state = st.session_state
session = state.setdefault("interview", {})


def start(topic=None):
    with st.spinner("Preparing your next question…"):
        info = api.start_interview(topic)
    if session.get("session_id") != info["session_id"]:
        session.clear()
        session.update(messages=[], facts=[], resolved=[], issues=[])
    session.update(info)
    messages = session["messages"]
    if messages and messages[-1]["role"] == "assistant":
        messages.pop()
    messages.append(dict(role="assistant", content=info["question"]))


def answer_turn(sid, text):
    try:
        with st.spinner("Saving to memory…" if text != "skip" else "Finding another question…"):
            result = api.send_answer(sid, text)
    except api.BackendError as exc:
        if exc.status == 409:
            start()
            session["warning"] = "The pending question changed. Review it before sending another answer."
        elif exc.status == 404:
            session.clear()
            session["warning"] = str(exc)
        elif exc.status == 401:
            raise
        else:
            session["warning"] = str(exc)
        return
    session["messages"].extend([dict(role="user", content="Skipped" if text == "skip" else text),
                                dict(role="assistant", content=result["next_question"])])
    session["facts"].extend(result["stored_facts"])
    session["issues"] = result["contradictions"]
    session["covered_topics"].extend(t for t in session["gap_topics"] if t not in result["gap_topics"])
    session["gap_topics"] = result["gap_topics"]
    session["resolved"].extend(result["resolved_gaps"])
    session["flash"] = result["resolved_gaps"]
    state.clear_answer = True


def guided():
    if warning := session.pop("warning", ""):
        st.warning(warning)
    if session.get("summary"):
        st.success(session["summary"])
    options = sorted(api.topics()["topics"], key=lambda t: t["fact_count"] > 0)
    labels = {t["slug"]: f"{t['label']} · {t['fact_count'] or 'New'}" for t in options}
    sid = session.get("session_id")
    with st.expander("Choose a topic", expanded=not sid):
        st.caption("New topics appear first. Leave the choice to RelayMind to prioritize open questions.")
        topic = st.pills("Focus", ["auto", *labels], default="auto",
                         format_func=lambda k:labels.get(k, "Let RelayMind choose"))
        topic = None if topic == "auto" else topic
        if topic:
            st.caption(next(t["hint"] for t in options if t["slug"] == topic))
        if st.button("Switch topic" if sid else "Start or resume interview", type="primary",
                     disabled=bool(sid and not topic)):
            start(topic)
            state.clear_answer = True
            st.rerun()
    if not sid:
        return
    if session["resumed"]:
        st.caption(f"Continuing session {session['session_number']} · Notes shown since opening this workspace")
    for question in session.pop("flash", []):
        st.toast("Resolved · " + question)
    chat, panel = st.columns([1.8, 1])
    pending = session.pop("pending", None)
    with chat:
        with st.container(height=300):
            render_chat(session["messages"])
        for issue in session["issues"]:
            st.warning(f"Earlier ({issue['old_source']}) · {issue['old']}  \nNow · {issue['new']}")
        text = editor("answer", "Your answer", "Explain how you handle this…")
        send, skip = st.columns(2)
        if send.button("Send answer", type="primary", disabled=bool(pending)):
            if text:
                session["pending"] = text
                st.rerun()
            else:
                st.warning("Type or dictate an answer first.")
        if skip.button("Skip question", disabled=bool(pending)):
            session["pending"] = "skip"
            st.rerun()
        if pending:
            answer_turn(sid, pending)
            st.rerun()
    with panel.container(border=True):
        st.subheader(f"Session {session['session_number']}")
        st.metric("Facts captured here", len(session["facts"]))
        if st.button("End session", width="stretch"):
            with st.spinner("Summarizing…"):
                result = api.end_interview(sid)
            session.clear()
            session["summary"] = f"{result['facts_stored']} facts · {result['summary']}"
            st.rerun()
        for q in session["open_gaps"]:
            if q in session["resolved"]:
                st.success("Resolved · " + q)
            else:
                st.info("Waiting for an answer · " + q)
        for label, key in [("Covered","covered_topics"), ("Still to cover","gap_topics")]:
            if session[key]:
                with st.expander(f"{label} · {len(session[key])}"):
                    st.write(" · ".join(session[key]))
        for fact in reversed(session["facts"]):
            st.text("✓ " + fact)


heading("Expert workspace", "Capture a decision, a process or an exception for the next person.")
interview, free = st.tabs(["Guided interview", "Share freely"])
with interview:
    try:
        guided()
    except api.BackendError as exc:
        if exc.status == 401:
            raise
        st.error(str(exc))
with free:
    share("free_note")
