"""Streamlit chat frontend for the RAG API.

Talks to the backend over HTTP. In Docker Compose, API_URL is http://backend:8000
(the backend's service name). Running locally it defaults to localhost.
"""

import os

import requests
import streamlit as st

API_URL = os.environ.get("API_URL", "http://localhost:8000")

st.set_page_config(page_title="RAG Assistant", page_icon=":material/menu_book:", layout="wide")


def get_health():
    """Returns the backend's /health response, or None if it can't be reached."""
    try:
        return requests.get(f"{API_URL}/health", timeout=5).json()
    except requests.exceptions.RequestException:
        return None


def ask_question(question):
    """Sends a question to /ask. Returns (data, error_message)."""
    try:
        r = requests.post(f"{API_URL}/ask", json={"question": question}, timeout=180)
    except requests.exceptions.ConnectionError:
        return None, "Can't reach the API. Is the backend running?"
    except requests.exceptions.Timeout:
        return None, "The model took too long to answer. Try again."
    if r.status_code == 503:
        return None, r.json().get("detail", "Ollama is not available.")
    if r.status_code == 422:
        return None, "Please type a question."
    if not r.ok:
        return None, f"API error {r.status_code}"
    return r.json(), None


def show_sources(sources, confidence):
    """Shows the confidence and the chunks the answer came from."""
    if not sources:
        return
    st.caption(f"Confidence: {confidence}")
    with st.expander(f"Sources ({len(sources)})"):
        for s in sources:
            st.markdown(f"**{s['source']}** (distance {s['distance']:.3f})")
            # remove the "#" heading marks so the notes show as plain text, not big titles
            text = " ".join(line.lstrip("#").strip() for line in s["text"].splitlines())
            st.caption(text[:300] + ("..." if len(text) > 300 else ""))


# --- Sidebar ---
with st.sidebar:
    st.title("RAG Assistant")
    health = get_health()
    if health:
        st.success("API: Connected")
        st.write(f"Ollama: {health.get('ollama', 'unknown')}")
        st.metric("Documents", health.get("documents", 0))
    else:
        st.error("API not available")

    if st.button("Re-index Documents"):
        try:
            r = requests.post(f"{API_URL}/ingest", timeout=300)
            st.toast(r.json().get("message", "Done"))
        except requests.exceptions.RequestException:
            st.toast("Ingestion failed")
        st.rerun()

    if st.button("Clear Chat"):
        st.session_state["messages"] = []
        st.rerun()

# --- Chat ---
st.title("Ask Your Documents")
st.caption("Answers come only from my course notes, with the sources they used.")

if "messages" not in st.session_state:
    st.session_state["messages"] = []

for msg in st.session_state["messages"]:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])
        if msg["role"] == "assistant":
            show_sources(msg.get("sources", []), msg.get("confidence", ""))

if question := st.chat_input("Ask a question about the notes"):
    st.session_state["messages"].append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.write(question)

    with st.chat_message("assistant"):
        with st.spinner("Searching the notes and thinking..."):
            data, error = ask_question(question)
        if error:
            st.error(error)
            st.session_state["messages"].append({"role": "assistant", "content": error})
        else:
            st.write(data["answer"])
            show_sources(data["sources"], data["confidence"])
            st.session_state["messages"].append({
                "role": "assistant",
                "content": data["answer"],
                "sources": data["sources"],
                "confidence": data["confidence"],
            })
