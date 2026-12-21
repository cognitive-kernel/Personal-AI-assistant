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
    memory_references,
    record_research_run,
    review_model_provenance,
    review_summary,
    sha256,
    source_discovery_summary,
    source_metadata,
)
from .feedback import set_message_feedback
from .infrastructure.legacy_learning_migration import migrate_legacy_learning_audit

__all__ = [
    "configure",
    "migrate_legacy_learning_audit",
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
    "review_summary",
    "source_metadata",
    "source_discovery_summary",
    "review_model_provenance",
    "memory_references",
    "sha256",
]
