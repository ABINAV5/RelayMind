"""Legacy link to the signed-in workspace."""
import streamlit as st
st.switch_page(st.session_state.routes["expert"])
