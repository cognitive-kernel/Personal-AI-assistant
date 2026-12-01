"""Backward-compatible host adapter for the portable Chat module."""
from __future__ import annotations

from .modules.chat import configure, hooks
from .modules.chat.history import (
    append_assistant_message, append_user_message, create_conversation,
    delete_conversation, get_conversation, get_recent_history,
    list_conversations, list_messages,
)

hooks.configure_candidate_sink(None)

__all__ = [
    "append_assistant_message", "append_user_message", "create_conversation",
    "delete_conversation", "get_conversation", "get_recent_history",
    "list_conversations", "list_messages",
]
