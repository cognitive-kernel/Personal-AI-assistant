"""Backward-compatible host adapter for the portable Chat module."""
from __future__ import annotations

from ... import learning_candidates
from ...modules.chat import configure, hooks
from ...modules.chat.history import (
    append_assistant_message, append_user_message, create_conversation,
    delete_conversation, get_conversation, get_recent_history,
    list_conversations, list_messages,
)

# Candidate staging is an optional Host integration port. Chat's persistence
# and task ownership never share or attach the Learning database.
configure()
def _stage_candidate(event: hooks.CandidateStagingEvent) -> None:
    """Translate Chat's versioned event into the Host's Learning integration."""
    if event.version != hooks.CANDIDATE_EVENT_VERSION:
        raise ValueError(f"Unsupported Chat candidate event version: {event.version}")
    learning_candidates.capture_chat_answer(
        conversation_id=event.conversation_id,
        message_id=event.message_id,
        user_message_id=event.user_message_id,
        task_id=event.task_id,
        user_query=event.user_query,
        answer=event.answer,
        created_at=event.created_at,
    )


hooks.configure_candidate_sink(_stage_candidate)

__all__ = [
    "append_assistant_message", "append_user_message", "create_conversation",
    "delete_conversation", "get_conversation", "get_recent_history",
    "list_conversations", "list_messages",
]
