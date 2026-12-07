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
from .audit import (
    get_research_run_metadata,
    import_research_audit_export,
    record_research_run,
)
from .feedback import set_message_feedback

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
    "get_research_run_metadata",
    "record_research_run",
    "set_message_feedback",
]
