import streamlit as st

import api_client as api
from components.ui import changes, tiles

heading, controls = st.columns([4, 1], vertical_alignment="center")
heading.title("Knowledge map")
if controls.button("Refresh", icon=":material/refresh:"):
    api.refresh()
with st.spinner("Reading team memory…"):
    data = api.get_knowledge_map()
st.caption("Offline sample data" if api.offline() else "Coverage and unanswered questions in your organization")
tiles([("Facts", data["total_facts"], "Captured in memory"),
       ("Interviews", data["sessions"], "Team sessions"),
       ("Entities", len(data["entities"]), "People, tools and processes"),
       ("Open questions", len(data["gaps"]), "Awaiting answers")])
if data.get("gap_topics"):
    st.info("Topics still to cover · " + " · ".join(data["gap_topics"]))
changes(data)

left, right = st.columns(2)
with left.container(border=True):
    st.subheader("Coverage by topic")
    st.caption("Expand a topic to see related people, vendors and systems.")
    peak = max([1] + [t["fact_count"] for t in data["topics"]])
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
    st.caption("No unanswered questions yet.")
