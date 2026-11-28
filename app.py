import os

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from src.shopping_agent import create_shopping_agent, initialize_database


st.set_page_config(page_title="AI Shopping Assistant", page_icon="🛒")
st.title("🛒 AI Shopping Assistant")
st.caption("Find products by price, rating, and preferences — then ask to order a specific item.")

@st.cache_resource
def ensure_database() -> None:
    initialize_database()


ensure_database()

if not os.getenv("GROQ_API_KEY"):
    st.error("Set GROQ_API_KEY in your environment or in a .env file to start chatting.")
    st.stop()

if "shopping_agent" not in st.session_state:
    st.session_state.shopping_agent = create_shopping_agent()
if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("What are you looking for?"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        response = st.session_state.shopping_agent.invoke(
            {"messages": st.session_state.messages}
        )
        answer = response["messages"][-1].content
        st.markdown(answer)
    st.session_state.messages.append({"role": "assistant", "content": answer})
