import streamlit as st


def render_chat(messages):
    for message in messages:
        avatar = ":material/person:" if message["role"] == "user" else ":material/hub:"
        with st.chat_message(message["role"], avatar=avatar):
            st.write(message["content"])
