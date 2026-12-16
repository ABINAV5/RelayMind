import streamlit as st

import api_client as api

heading, controls = st.columns([4, 1], vertical_alignment="center")
heading.title("Knowledge map")
if controls.button("Refresh", icon=":material/refresh:"):
    st.rerun()
if st.session_state.demo:
    st.caption("Demo · Based on five sample interviews and notes from this tab. Gaps include demo questions only.")
else:
    st.caption("Live · Everything RelayMind has captured in this team's memory.")
try:
    data = api.get_knowledge_map()
except api.BackendError as error:
    st.error(str(error))
    st.stop()
if not data["total_facts"]:
    st.info("No knowledge captured yet. Start an interview.")
    st.stop()
for col, (label, count) in zip(st.columns(4), [
        ("Facts captured", data["total_facts"]), ("Interviews", data["sessions"]),
        ("Entities", len(data["entities"])), ("Open gaps", len(data["gaps"]))]):
    col.metric(label, count)

left, right = st.columns(2)
with left.container(border=True):
    st.subheader("Coverage by topic")
    st.caption("Expand a topic to see related people, vendors and systems.")
    peak = max(t["fact_count"] for t in data["topics"])
    for row in data["topics"]:
        with st.expander(f"{row['topic']}  ·  {row['fact_count']}"):
            st.write(" · ".join(row["entities"]))
        st.progress(row["fact_count"] / peak)
with right.container(border=True):
    st.subheader("Entity directory")
    types = st.multiselect("Filter by type", sorted({r["type"] for r in data["entities"]}),
                           placeholder="All types", label_visibility="collapsed")
    st.dataframe([{"Name": r["name"], "Type": r["type"].title(), "Facts": r["fact_count"]}
                  for r in data["entities"] if not types or r["type"] in types],
                 hide_index=True, width="stretch", height=395)
st.subheader("Knowledge gaps")
if data["gaps"]:
    st.caption("Cover these questions in the next interview.")
    st.dataframe(data["gaps"], hide_index=True, width="stretch")
else:
    st.caption("No unanswered demo questions yet.")
