"""Backward-compatible host adapter for the portable Chat module."""
from __future__ import annotations

from . import db, learning_candidates
from .modules.chat import configure, hooks
from .modules.chat.history import (
    append_assistant_message, append_user_message, create_conversation,
    delete_conversation, get_conversation, get_recent_history,
    list_conversations, list_messages,
)

# Only the task database path is injected for cross-database lease fencing.
# Conversation and audit records remain in Chat-owned SQLite databases.
configure(learning_database_path=lambda: db.defaults.learning_db_path)
hooks.configure_candidate_sink(learning_candidates.capture_chat_answer)

__all__ = [
    "append_assistant_message", "append_user_message", "create_conversation",
    "delete_conversation", "get_conversation", "get_recent_history",
    "list_conversations", "list_messages",
]
