"""Host compatibility facade for the portable Chat history API."""
from __future__ import annotations

from .host.adapters import chat_history as _host_adapter
from .modules.chat import history as _implementation

configure = _host_adapter.configure


def __getattr__(name: str):
    return getattr(_implementation, name)


__all__ = [
    "configure",
    "append_assistant_message",
    "append_user_message",
    "create_conversation",
    "delete_conversation",
    "get_conversation",
    "get_recent_history",
    "list_conversations",
    "list_messages",
]
