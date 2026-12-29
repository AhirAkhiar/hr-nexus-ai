from typing import Any

import httpx
import streamlit as st

from frontend.api_client import APIClient


def _render_sources(sources: list[dict[str, Any]]) -> None:
    if not sources:
        return
    with st.expander(f"Policy Sources ({len(sources)})"):
        for src in sources:
            st.markdown(
                f"**{src['title']}** (`{src['category']}`, chunk {src['chunk_index']}, score {src['score']})"
            )
            st.caption(src.get("excerpt", ""))


def render_chat_interface(client: APIClient, token: str) -> None:
    """Interactive HR AI Assistant backed by Knowledge Agent & conversation history."""
    st.header("AI HR Assistant")

    try:
        status_info = client.get_chat_status(token)
        if status_info.get("ollama_reachable"):
            st.success(f"LLM Status: {status_info.get('detail')}")
        else:
            st.warning(
                f"LLM Status: {status_info.get('detail')} — "
                "Document retrieval works offline and returns grounded policy excerpts."
            )
    except httpx.HTTPError:
        st.warning("Could not query LLM status.")

    try:
        conversations = client.list_conversations(token)
    except httpx.HTTPError as exc:
        st.error(f"Could not load conversations: {exc}")
        conversations = []

    col_select, col_new = st.columns([4, 1])
    conv_options: dict[str, int | None] = {"New Conversation": None}
    for conv in conversations:
        conv_options[f"#{conv['id']} — {conv['title']}"] = conv["id"]

    active_id = st.session_state.get("active_conversation_id")
    labels = list(conv_options.keys())
    default_index = 0
    for idx, label in enumerate(labels):
        if conv_options[label] == active_id:
            default_index = idx
            break

    selected_label = col_select.selectbox(
        "Conversation", labels, index=default_index
    )
    st.session_state["active_conversation_id"] = conv_options[selected_label]

    if col_new.button("New Chat", use_container_width=True):
        st.session_state["active_conversation_id"] = None
        st.rerun()

    current_conv_id = st.session_state.get("active_conversation_id")
    if current_conv_id is not None:
        try:
            messages = client.get_messages(token, current_conv_id)
            for msg in messages:
                with st.chat_message(msg["role"]):
                    if msg["role"] == "assistant" and msg.get("agent_name"):
                        st.caption(f"Routed to `{msg['agent_name']}`")
                    st.markdown(msg["content"])
                    if msg["role"] == "assistant":
                        _render_sources(msg.get("sources") or [])
        except httpx.HTTPError as exc:
            st.error(f"Failed to load messages: {exc}")
    else:
        st.info(
            "Ask an HR policy question (e.g., 'What is the annual leave policy?' or "
            "'How long is the probation period?')."
        )

    prompt = st.chat_input("Ask HR Nexus AI about company policies...")
    if prompt:
        with st.chat_message("user"):
            st.markdown(prompt)
        try:
            reply = client.send_chat(token, prompt, conversation_id=current_conv_id)
            st.session_state["active_conversation_id"] = reply["conversation_id"]
            with st.chat_message("assistant"):
                st.markdown(reply["answer"])
                _render_sources(reply.get("sources") or [])
            st.rerun()
        except httpx.HTTPStatusError as exc:
            st.error(f"Chat error: {exc.response.text}")
        except httpx.RequestError as exc:
            st.error(f"Backend connection error: {exc}")
