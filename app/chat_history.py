"""Backward-compatible host adapter for the portable Chat module."""
from __future__ import annotations

from . import db, learning_candidates
from .modules.chat import configure
from .modules.chat import hooks
from .modules.chat.history import (
    append_assistant_message, append_user_message, create_conversation,
    delete_conversation, get_conversation, get_recent_history,
    list_conversations, list_messages,
)

# Resolve paths at call time: tests and deployments may override db.defaults.
configure(
    settings_connection_factory=db.settings_connection,
    learning_connection_factory=db.learning_connection,
    learning_database_path=lambda: db.defaults.learning_db_path,
)
hooks.configure_candidate_sink(learning_candidates.capture_chat_answer)

__all__ = [
    "append_assistant_message", "append_user_message", "create_conversation",
    "delete_conversation", "get_conversation", "get_recent_history",
    "list_conversations", "list_messages",
]
