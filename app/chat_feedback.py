"""Backward-compatible host adapter for portable Chat feedback persistence."""
from __future__ import annotations

from . import db
from .modules.chat import configure
from .modules.chat.feedback import set_message_feedback

configure(
    settings_connection_factory=db.settings_connection,
    learning_connection_factory=db.learning_connection,
    learning_database_path=lambda: db.defaults.learning_db_path,
)

__all__ = ["set_message_feedback"]
