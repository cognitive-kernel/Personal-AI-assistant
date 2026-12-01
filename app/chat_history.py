"""Backward-compatible host adapter for the portable Chat module."""
from __future__ import annotations

from . import learning_candidates
from .modules.chat import configure, hooks
from .modules.chat.history import (
    append_assistant_message, append_user_message, create_conversation,
    delete_conversation, get_conversation, get_recent_history,
    list_conversations, list_messages,
)

# Candidate staging is an optional Host integration port. Chat's persistence
# and task ownership never share or attach the Learning database.
configure()
hooks.configure_candidate_sink(learning_candidates.capture_chat_answer)

__all__ = [
    "append_assistant_message", "append_user_message", "create_conversation",
    "delete_conversation", "get_conversation", "get_recent_history",
    "list_conversations", "list_messages",
]
