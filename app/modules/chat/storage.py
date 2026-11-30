"""Module-owned SQLite persistence and host adapter ports for Chat.

The module is standalone by default. Hosts may inject connection factories and
an optional learning-candidate sink without exposing host internals to this package.
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterator

ConnectionFactory = Callable[[], object]
PathProvider = Callable[[], str | os.PathLike[str]]

_settings_factory: ConnectionFactory | None = None
_learning_factory: ConnectionFactory | None = None
_learning_path: Path | None = None
_learning_path_provider: PathProvider | None = None

def _default_path(env_name: str, filename: str) -> Path:
    configured = os.environ.get(env_name)
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path.home() / ".chat-module" / filename).resolve()

@contextmanager
def _connect(path: Path, *, audit: bool = False) -> Iterator[sqlite3.Connection]:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 30000")
    try:
        if audit:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS chat_research_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query_sha256 TEXT NOT NULL,
                    answer_sha256 TEXT NOT NULL,
                    route TEXT NOT NULL,
                    source_count INTEGER NOT NULL DEFAULT 0,
                    sources_json TEXT NOT NULL,
                    review_status TEXT NOT NULL,
                    review_summary_json TEXT,
                    memory_refs_json TEXT NOT NULL,
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
        else:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS chat_conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL REFERENCES chat_conversations(id) ON DELETE CASCADE,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
                    content TEXT NOT NULL,
                    task_id INTEGER UNIQUE,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_chat_messages_conversation_id
                    ON chat_messages(conversation_id, id);
                CREATE TABLE IF NOT EXISTS chat_message_feedback (
                    message_id INTEGER PRIMARY KEY REFERENCES chat_messages(id) ON DELETE CASCADE,
                    rating INTEGER NOT NULL CHECK(rating IN (-1, 1)),
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()

@contextmanager
def _default_settings_connection():
    with _connect(_default_path("CHAT_MODULE_DB_PATH", "chat.sqlite3")) as connection:
        yield connection

@contextmanager
def _default_learning_connection():
    # Keep the standalone task-ownership port compatible while ensuring the
    # shared audit schema is initialized by Chat's checksummed database owner.
    from . import database
    database.initialize_store()
    with _connect(_default_path("CHAT_MODULE_AUDIT_DB_PATH", "chat-audit.sqlite3"), audit=True) as connection:
        yield connection

def configure(*, settings_connection_factory: ConnectionFactory | None = None,
              learning_connection_factory: ConnectionFactory | None = None,
              learning_database_path: str | os.PathLike[str] | PathProvider | None = None) -> None:
    """Inject host-owned storage through callable ports; no host package is imported."""
    global _settings_factory, _learning_factory, _learning_path, _learning_path_provider
    _settings_factory = settings_connection_factory
    _learning_factory = learning_connection_factory
    _learning_path_provider = learning_database_path if callable(learning_database_path) else None
    _learning_path = Path(learning_database_path).expanduser().resolve() if learning_database_path and not callable(learning_database_path) else None

def settings_connection():
    return (_settings_factory or _default_settings_connection)()

def learning_connection():
    return (_learning_factory or _default_learning_connection)()

def learning_database_path() -> Path:
    if _learning_path_provider is not None:
        return Path(_learning_path_provider()).expanduser().resolve()
    return _learning_path or _default_path("CHAT_MODULE_AUDIT_DB_PATH", "chat-audit.sqlite3")
