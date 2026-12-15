import streamlit as st

import api_client as api
from components.chat import render_chat

state = st.session_state
demo = state.demo
mode = "demo" if demo else "live"
s = state.setdefault("interview_" + mode, {})
st.title("Expert interview")
st.caption("Demo · Notes stay in this tab." if demo else
           "Accounts payable · Responses are recorded as Suresh and shared with the team.")
if state.offline:
    st.warning("Reconnect in the sidebar to continue. Your local transcript is still available.")

if not s.get("id"):
    if s.get("summary"):
        st.success(s["summary"])
    with st.container(border=True):
        if demo:
            st.subheader(f"Session {api.preview()['sessions'] + 1} · Payment exceptions")
            st.write("Confirm the ageing report deadline and CFO approval limit, then explain urgent payments.")
        else:
            st.subheader("Interview Suresh")
            st.write("Continue the last unfinished interview or start a new one based on the team’s open questions.")
        if st.button("Start new session" if demo else "Start or resume interview",
                     type="primary", icon=":material/mic:", disabled=state.offline):
            with st.spinner("Preparing questions…"):
                info = api.start_interview("Suresh")
            s.clear()
            s.update(id=info["session_id"], number=info["session_number"], resumed=info["resumed"],
                     messages=[dict(role="assistant", content=info["question"])], facts=[],
                     gaps=info["gap_topics"], covered=info["covered_topics"], issues=[],
                     waiting=info["open_gaps"], resolved=[])
            st.rerun()
    if demo:
        st.subheader("Sample interviews")
        for record in reversed(api.SESSIONS):
            with st.expander(f"{record['session']:02} · {record['title']}"):
                st.caption(f"Suresh · {record['date']}")
                for turn in record["turns"]:
                    st.markdown("**" + turn["question"] + "**")
                    st.write(turn["answer"])
    st.stop()

sid = s["id"]
if s["resumed"]:
    st.info(f"Continuing session {s['number']}. Showing the transcript from this point onward.")
chat, panel = st.columns([2, 1])
pending = s.pop("pending", None)
blocked = state.offline or bool(pending) or s.get("stale", False)
with chat:
    render_chat(s["messages"])
    if s.get("error"):
        st.error(s["error"])
        if s.get("draft"):
            st.caption("Unsent or unconfirmed answer")
            st.text(s["draft"])
        if s.get("stale") and st.button("Return to interview start"):
            s.clear()
            st.rerun()
    answer = st.chat_input("Share a process, exception or contact…", max_chars=4000,
                           disabled=blocked, key="answer_" + mode)
    if answer and answer.strip():
        s["pending"] = answer.strip()
        st.rerun()
    if pending:
        try:
            with st.spinner("Saving to demo memory…" if demo else "Saving to memory…"):
                result = api.send_answer(sid, pending)
        except api.BackendError as exc:
            s.update(error=str(exc), draft=pending, stale=exc.status in (404, 409))
        else:
            s.update(error=None, draft=None)
            s["messages"].extend([dict(role="user", content=pending),
                                  dict(role="assistant", content=result["next_question"])])
            s["facts"].extend(result["stored_facts"])
            s["issues"] = result["contradictions"]
            s["covered"].extend(t for t in s["gaps"] if t not in result["gap_topics"])
            s["gaps"] = result["gap_topics"]
            s["resolved"].extend(result["resolved_gaps"])
            s["flash"] = result["resolved_gaps"] or result["stored_facts"]
        st.rerun()

with panel.container(border=True):
    for fact in s.pop("flash", []):
        st.toast(("Resolved · " if fact in s["resolved"] else "Captured · ") + fact)
    st.subheader(f"Session {s['number']}")
    st.metric("Facts since resuming" if s["resumed"] else "Facts captured", len(s["facts"]))
    for c in s["issues"]:
        st.warning(f"Earlier ({c['old_source']}) · {c['old']}\n\nNow · {c['new']}\n\nWhich is correct?")
    if s["waiting"]:
        st.caption("ANJALI’S QUESTIONS")
        for q in s["waiting"]:
            if q in s["resolved"]:
                st.success("Resolved · " + q)
            else:
                st.write(q)
    for label, topics, color in [("Covered", s["covered"], "green"), ("Still to cover", s["gaps"], "orange")]:
        if topics:
            st.caption(label.upper())
            st.write(" ".join(f":{color}-background[{t}]" for t in topics))
    if st.button("End session", width="stretch", disabled=blocked):
        try:
            with st.spinner("Summarizing the interview…"):
                result = api.end_interview(sid)
        except api.BackendError as exc:
            s.update(error=str(exc), stale=exc.status in (404, 409))
        else:
            s.clear()
            s["summary"] = (f"Session {result['session_number']} · {result['facts_stored']} facts"
                            + "\n\n" + result["summary"])
        st.rerun()
    for fact in reversed(s["facts"]):
        st.text(fact)
