"""
RelayMind — Knowledge Map. Overview of everything captured in memory.

WHAT TO BUILD
-------------
Data source: api_client.get_knowledge_map()  (one call, cache with
st.cache_data(ttl=30) and add a "🔄 Refresh" button that clears the cache).

1. Header: "🗺️ Knowledge Map — What RelayMind knows"

2. Metrics row (st.metric): Total facts | Interview sessions | Entities | Open gaps

3. Topics section:
   - Bar chart (plotly or st.bar_chart) of fact_count per topic
     (e.g. Vendor quirks, GST/HSN, Payment runs, Month-end close, Contacts, Systems).
   - Under it, each topic as an expander listing its entities.

4. Entities table (pandas DataFrame via st.dataframe):
   columns Name | Type (vendor/system/person/process) | Facts
   with a type filter (st.multiselect).

5. Knowledge gaps section:
   - Table of questions the agent could NOT answer (question, asked_by, date).
   - Caption: "These should be covered in the next interview session."
   - Button "Use in next interview" is optional / nice-to-have.

6. (Optional, only if time) An entity graph (plotly network or pyvis)
   linking topics -> entities.

EDGE CASES
- Empty memory -> friendly empty state: "No knowledge captured yet — start an interview."
- Backend error -> st.error.
"""
