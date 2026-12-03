"""Backward-compatible Host adapter for the portable Chat module."""
from __future__ import annotations

import os

from ...config import defaults
from ...modules.chat import configure, hooks
from ...modules.chat.adapters.learning import configure_learning_client, stage_candidate
from ...modules.chat.history import (
    append_assistant_message, append_user_message, create_conversation,
    delete_conversation, get_conversation, get_recent_history,
    list_conversations, list_messages,
)

# Chat communicates with Learning only through its versioned loopback HTTP client.
configure()
configure_learning_client(
    base_url=os.getenv("CHAT_LEARNING_API_BASE_URL", f"http://127.0.0.1:{defaults.port}"),
    timeout_seconds=float(os.getenv("CHAT_LEARNING_API_TIMEOUT_SECONDS", "2")),
    token=os.getenv("LEARNING_API_TOKEN"),
)
hooks.configure_candidate_sink(stage_candidate)

__all__ = [
    "append_assistant_message", "append_user_message", "create_conversation",
    "delete_conversation", "get_conversation", "get_recent_history",
    "list_conversations", "list_messages",
]
