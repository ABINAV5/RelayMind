from concurrent.futures import ThreadPoolExecutor, as_completed

import streamlit as st

import api_client as api
from components.memory_toggle import memory_toggle
from components.source_card import render_sources

state = st.session_state
demo = api.offline()
history = state.setdefault("demo_history" if demo else "ask_history", [])


def show(result):
    if "error" in result:
        st.error(result["error"])
        return
    if result["use_memory"] and not result["known"]:
        st.info(result["answer"] + (" Logged as a knowledge gap." if result.get("gap_logged") else ""))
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
        key = ("sourced" if mode else "general") if fresh else None
        with col.container(border=True, key=key):
            st.markdown("**With Hindsight memory**" if mode else "**Without memory**")
            slots[mode] = st.empty()
            if mode in results:
                with slots[mode].container():
                    show(results[mode])
            else:
                slots[mode].caption("Searching team knowledge…" if mode else "Preparing general answer…")
    return slots


def render():
    from components.mic_input import editor
    from components.notes import share
    st.title("Ask RelayMind")
    st.caption("Choose a sample question for this offline demo." if demo else
               "Ask about your team’s work and check the original notes.")
    with st.container(border=True):
        left, right = st.columns(2)
        compare = right.toggle("Compare side by side", key="compare")
        right.caption("See what team memory adds to the answer.")
        with left:
            memory = memory_toggle()
        q = editor("question", "Your question", "Ask about a decision, process or contact…", 1000)
        question = q if st.button("Ask RelayMind", type="primary", icon=":material/arrow_upward:") else ""
    with st.expander("Suggested questions", expanded=not question and not history):
        try:
            examples = api.suggestions()
        except api.BackendError as exc:
            if exc.status == 401:
                raise
            st.caption("Suggestions unavailable. You can still type your question.")
        else:
            options = examples["suggestions"]
            if not options:
                st.info(examples.get("message") or "No suggestions yet.")
            cols = st.columns(2)
            for i, item in enumerate(options[:6]):
                if cols[i%2].button(item["question"], key=f"pick{i}", width="stretch"):
                    question = item["question"]
            if len(options) > 6:
                choice = st.selectbox("Browse all questions", [x["question"] for x in options], index=None)
                if st.button("Ask selected question", disabled=not choice):
                    question = choice
    if question and len(question) < 3:
        st.warning("Enter three or more characters.")
        question = ""
    if question:
        modes = [False, True] if compare else [memory]
        results = {}
        slots = display(question, modes, results, True)
        with st.spinner("Preparing answers…"):
            if demo:
                results.update({m: api.ask(question, m) for m in modes})
                for m in modes:
                    with slots[m].container():
                        show(results[m])
            else:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    token = state.auth["access_token"]
                    tasks = {pool.submit(api.ask, question, m, token=token):m for m in modes}
                    for task in as_completed(tasks):
                        m = tasks[task]
                        try:
                            results[m] = task.result()
                        except api.BackendError as exc:
                            if exc.status == 401:
                                raise
                            results[m] = {"error": str(exc)}
                        with slots[m].container():
                            show(results[m])
        if any(r.get("gap_logged") for r in results.values()):
            api.refresh()
        history.insert(0, (question, modes, results))
        state["clear_question"] = True  # empty the box for the next question
        st.rerun()
    elif history:
        display(*history[0], fresh=True)
    if len(history) > 1:
        st.subheader("Previous questions")
        for n, turn in enumerate(history[1:], 1):
            with st.expander(f"{n}. {turn[0]}"):
                display(*turn)
    if history and st.button("Clear history"):
        history.clear()
        st.rerun()
    with st.expander("Add an update", icon=":material/add_circle:"):
        share("update")
    if state.auth["user"]["role"] == "successor":
        with st.expander("My open questions"):
            with st.spinner("Checking open questions…"):
                gaps = api.get_knowledge_map()["gaps"]
            mine = [g for g in gaps if g["asked_by"] == state.auth["user"]["name"]]
            st.caption("An expert will be asked about these in their next interview." if mine else "No open questions.")
            for g in mine:
                st.write(g["question"])
                st.caption(g["date"])


render()
