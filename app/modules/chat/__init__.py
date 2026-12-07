"""Portable Chat module public API."""
from .storage import configure
from .domain import hooks as hooks
from .adapters.learning import configure_learning_client
from .history import (
    append_assistant_message,
    append_user_message,
    create_conversation,
    delete_conversation,
    get_conversation,
    get_recent_history,
    list_conversations,
    list_messages,
)
from .audit import import_research_audit_export

__all__ = [
    "configure",
    "hooks",
    "configure_learning_client",
    "append_assistant_message",
    "append_user_message",
    "create_conversation",
    "delete_conversation",
    "get_conversation",
    "get_recent_history",
    "list_conversations",
    "list_messages",
    "import_research_audit_export",
]
