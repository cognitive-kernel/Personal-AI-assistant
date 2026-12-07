"""Backward-compatible Host adapter for the portable Chat module."""
from __future__ import annotations

import os

from ...config import defaults

# The module performs the one-time import from this read-only legacy source.
os.environ.setdefault("CHAT_LEGACY_DB_PATH", str(defaults.settings_db_path))

from ...modules.chat import (
    append_assistant_message,
    append_user_message,
    configure,
    configure_learning_client,
    create_conversation,
    delete_conversation,
    get_conversation,
    get_recent_history,
    list_conversations,
    list_messages,
)

# Chat communicates with Learning only through its versioned loopback HTTP client.
try:
    _learning_timeout = min(10.0, max(0.1, float(os.getenv("CHAT_LEARNING_API_TIMEOUT_SECONDS", "2"))))
except (TypeError, ValueError):
    _learning_timeout = 2.0
def _learning_enabled_from_environment() -> bool:
    value = os.getenv("CHAT_LEARNING_API_ENABLED", "0").strip().casefold()
    return value in {"1", "true", "yes", "on"}


_learning_enabled = _learning_enabled_from_environment()
try:
    configure_learning_client(
        base_url=os.getenv("CHAT_LEARNING_API_BASE_URL", f"http://127.0.0.1:{defaults.port}"),
        timeout_seconds=_learning_timeout,
        token=os.getenv("LEARNING_API_TOKEN"),
        enabled=_learning_enabled,
    )
except ValueError:
    # Invalid optional integration settings disable the feature, not Chat startup.
    configure_learning_client(base_url=None, timeout_seconds=2.0, enabled=False)

__all__ = [
    "append_assistant_message", "append_user_message", "create_conversation",
    "delete_conversation", "get_conversation", "get_recent_history",
    "list_conversations", "list_messages", "configure",
]
