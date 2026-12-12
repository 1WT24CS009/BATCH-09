import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

import requests
import streamlit as st


CHATS_DIR = Path(__file__).resolve().parent / "chats"
CHATS_DIR.mkdir(parents=True, exist_ok=True)

MODELS = {
    "GPT-4o mini": "openai/gpt-4o-mini",
    "Claude Haiku": "anthropic/claude-3.5-haiku",
}

DEFAULT_SYSTEM_PROMPT = "You are a helpful, concise AI assistant."


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def safe_title(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return "New chat"
    return cleaned[:48]


def conversation_path(conversation_id: str) -> Path:
    return CHATS_DIR / f"{conversation_id}.json"


def load_conversation(conversation_id: str) -> dict:
    path = conversation_path(conversation_id)
    if not path.exists():
        return new_conversation()

    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, dict) or not isinstance(data.get("messages"), list):
            return new_conversation()
        return data
    except (json.JSONDecodeError, OSError):
        return new_conversation()


def new_conversation() -> dict:
    conversation_id = str(uuid.uuid4())
    now = utc_now()
    return {
        "id": conversation_id,
        "title": "New chat",
        "model": MODELS["GPT-4o mini"],
        "system_prompt": DEFAULT_SYSTEM_PROMPT,
        "messages": [],
        "created_at": now,
        "updated_at": now,
    }


def save_conversation(conversation: dict) -> None:
    conversation["updated_at"] = utc_now()
    path = conversation_path(conversation["id"])
    temporary_path = path.with_suffix(".tmp")
    with temporary_path.open("w", encoding="utf-8") as file:
        json.dump(conversation, file, ensure_ascii=False, indent=2)
    temporary_path.replace(path)


def list_conversations() -> list[dict]:
    conversations = []
    for path in CHATS_DIR.glob("*.json"):
        try:
            with path.open("r", encoding="utf-8") as file:
                data = json.load(file)
            if isinstance(data, dict) and data.get("id"):
                conversations.append(data)
        except (json.JSONDecodeError, OSError):
            continue
    return sorted(conversations, key=lambda item: item.get("updated_at", ""), reverse=True)


def get_api_key() -> str:
    try:
        key = st.secrets["OPENROUTER_API_KEY"]
        if key:
            return str(key)
    except (KeyError, FileNotFoundError):
        pass
    return os.getenv("OPENROUTER_API_KEY", "")


def openrouter_chat(
    api_key: str,
    model: str,
    system_prompt: str,
    messages: list[dict],
    stream: bool,
) -> requests.Response:
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system_prompt}, *messages],
        "stream": stream,
    }
    return requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": os.getenv("OPENROUTER_APP_URL", ""),
            "X-Title": "GhousiaWomenPower-GPT",
        },
        json=payload,
        stream=stream,
        timeout=(10, 180),
    )


def stream_openrouter(response: requests.Response) -> Iterator[str]:
    for line in response.iter_lines(decode_unicode=True):
        if not line or not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        try:
            payload = json.loads(data)
            choices = payload.get("choices", [])
            if choices:
                delta = choices[0].get("delta") or {}
                content = delta.get("content")
                if content:
                    yield content
        except json.JSONDecodeError:
            continue


def non_stream_openrouter(response: requests.Response) -> str:
    data = response.json()
    choices = data.get("choices", [])
    if not choices:
        raise RuntimeError(data.get("error", {}).get("message", "No response returned."))
    return choices[0]["message"]["content"]


st.set_page_config(
    page_title="GhousiaWomenPower-GPT",
    page_icon="GW",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    [data-testid="stAppViewContainer"] { background: var(--background-color); }
    [data-testid="stChatMessage"] {
        background: transparent;
        border: 0;
        padding: 0.75rem 0;
    }
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
        flex-direction: row-reverse;
    }
    [data-testid="stChatMessageUser"] {
        background: #2f2f2f;
        color: white;
        border-radius: 18px;
        max-width: 72%;
        margin-left: auto;
    }
    [data-testid="stSidebar"] { min-width: 280px; }
    .block-container { max-width: 920px; padding-top: 2rem; }
    div[data-testid="stChatInput"] {
        max-width: 920px;
        margin: auto;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if "conversation_id" not in st.session_state:
    recent = list_conversations()
    if recent:
        st.session_state.conversation_id = recent[0]["id"]
        st.session_state.conversation = load_conversation(recent[0]["id"])
    else:
        st.session_state.conversation = new_conversation()
        st.session_state.conversation_id = st.session_state.conversation["id"]

conversation = st.session_state.conversation

with st.sidebar:
    st.title("GhousiaWomenPower")

    if st.button("New chat", use_container_width=True, type="primary"):
        conversation = new_conversation()
        st.session_state.conversation = conversation
        st.session_state.conversation_id = conversation["id"]
        save_conversation(conversation)
        st.rerun()

    st.subheader("Recents")
    recent_conversations = list_conversations()
    if not recent_conversations:
        st.caption("No saved chats")

    for item in recent_conversations:
        col1, col2 = st.columns([5, 1])
        with col1:
            if st.button(
                item.get("title", "New chat"),
                key=f"open-{item['id']}",
                use_container_width=True,
            ):
                st.session_state.conversation = load_conversation(item["id"])
                st.session_state.conversation_id = item["id"]
                st.rerun()
        with col2:
            if st.button("...", key=f"delete-{item['id']}", help="Delete conversation"):
                st.session_state.confirm_delete_id = item["id"]
                st.rerun()

    confirm_delete_id = st.session_state.pop("confirm_delete_id", None)
    if confirm_delete_id:
        st.warning("Delete this conversation?")
        yes, no = st.columns(2)
        if yes.button("Delete", key="confirm-delete", type="primary"):
            path = conversation_path(confirm_delete_id)
            if path.exists():
                path.unlink()
            remaining = list_conversations()
            if confirm_delete_id == st.session_state.conversation_id:
                if remaining:
                    st.session_state.conversation = load_conversation(remaining[0]["id"])
                    st.session_state.conversation_id = remaining[0]["id"]
                else:
                    st.session_state.conversation = new_conversation()
                    st.session_state.conversation_id = st.session_state.conversation["id"]
                    save_conversation(st.session_state.conversation)
            st.rerun()
        if no.button("Cancel", key="cancel-delete"):
            st.rerun()

    st.divider()

    model_names = list(MODELS)
    current_model_name = next(
        (name for name, model_id in MODELS.items() if model_id == conversation.get("model")),
        model_names[0],
    )
    selected_model_name = st.selectbox("Model", model_names, index=model_names.index(current_model_name))
    conversation["model"] = MODELS[selected_model_name]

    st.subheader("System prompt")
    system_prompt = st.text_area(
        "Instructions",
        value=conversation.get("system_prompt", DEFAULT_SYSTEM_PROMPT),
        height=140,
        label_visibility="collapsed",
    )
    col_save, _ = st.columns([1, 2])
    if col_save.button("Save", use_container_width=True):
        conversation["system_prompt"] = system_prompt
        save_conversation(conversation)
        st.toast("System prompt saved")

    streaming = st.toggle("Streaming", value=True)

st.title("Chat")

for message in conversation["messages"]:
    with st.chat_message(message["role"], avatar=None):
        st.markdown(message["content"])

prompt = st.chat_input("Message GhousiaWomenPower-GPT")
if prompt:
    conversation["messages"].append({"role": "user", "content": prompt})
    if conversation["title"] == "New chat":
        conversation["title"] = safe_title(prompt)
    save_conversation(conversation)

    with st.chat_message("user", avatar=None):
        st.markdown(prompt)

    api_key = get_api_key()
    if not api_key:
        with st.chat_message("assistant", avatar=None):
            st.error(
                "OpenRouter API key is not configured. "
                "Set OPENROUTER_API_KEY in .streamlit/secrets.toml or as an environment variable."
            )
    else:
        try:
            response = openrouter_chat(
                api_key,
                conversation["model"],
                conversation["system_prompt"],
                conversation["messages"],
                streaming,
            )
            if not response.ok:
                detail = response.text
                try:
                    detail = response.json().get("error", {}).get("message", detail)
                except requests.JSONDecodeError:
                    pass
                raise RuntimeError(detail)

            with st.chat_message("assistant", avatar=None):
                if streaming:
                    assistant_text = st.write_stream(stream_openrouter(response))
                else:
                    assistant_text = non_stream_openrouter(response)
                    st.markdown(assistant_text)

            conversation["messages"].append(
                {"role": "assistant", "content": assistant_text}
            )
            save_conversation(conversation)
        except (requests.RequestException, RuntimeError, json.JSONDecodeError) as error:
            with st.chat_message("assistant", avatar=None):
                st.error(f"Unable to complete the request: {error}")

