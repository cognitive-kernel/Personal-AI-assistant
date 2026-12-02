"""Module-owned SQLite persistence and host adapter ports for Chat.

The default conversation store is private to Chat and uses checksummed,
transactional migrations. Hosts may inject an external connection factory;
in that mode the host owns the injected database schema lifecycle.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterator

ConnectionFactory = Callable[[], object]

_SETTINGS_MIGRATION_TABLE = "chat_module_migrations"
_SETTINGS_MIGRATION_NAME = "chat-conversation-history"
_SETTINGS_MIGRATION_VERSION = 1
_SETTINGS_MIGRATION_STATEMENTS = (
    """CREATE TABLE IF NOT EXISTS chat_conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS chat_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id INTEGER NOT NULL REFERENCES chat_conversations(id) ON DELETE CASCADE,
        role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
        content TEXT NOT NULL,
        task_id INTEGER UNIQUE,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS chat_message_feedback (
        message_id INTEGER PRIMARY KEY REFERENCES chat_messages(id) ON DELETE CASCADE,
        rating INTEGER NOT NULL CHECK(rating IN (-1, 1)),
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE INDEX IF NOT EXISTS idx_chat_messages_conversation_id
       ON chat_messages(conversation_id, id)""",
)


class ChatStorageError(RuntimeError):
    """Raised when the private Chat conversation store cannot be trusted."""


class UntrackedConversationSchemaError(ChatStorageError):
    """Raised when an existing database has an unknown, untracked schema."""


_settings_factory: ConnectionFactory | None = None


def _default_path(env_name: str, filename: str) -> Path:
    configured = os.environ.get(env_name)
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path.home() / ".chat-module" / filename).resolve()


def _settings_checksum() -> str:
    payload = json.dumps(
        {
            "version": _SETTINGS_MIGRATION_VERSION,
            "name": _SETTINGS_MIGRATION_NAME,
            "statements": _SETTINGS_MIGRATION_STATEMENTS,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _legacy_conversation_schema_matches(connection: sqlite3.Connection) -> bool:
    expected_tables = {
        "chat_conversations", "chat_messages", "chat_message_feedback",
    }
    tables = {
        str(row[0]) for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
    }
    if tables - {_SETTINGS_MIGRATION_TABLE} != expected_tables:
        return False

    expected_columns = {
        "chat_conversations": ("id", "title", "created_at", "updated_at"),
        "chat_messages": ("id", "conversation_id", "role", "content", "task_id", "created_at"),
        "chat_message_feedback": ("message_id", "rating", "updated_at"),
    }
    for table, columns in expected_columns.items():
        actual = tuple(
            str(row["name"]) for row in connection.execute(f"PRAGMA table_info({table})")
        )
        if actual != columns:
            return False

    def normalize_sql(value: str) -> str:
        return " ".join(value.casefold().split()).replace("create table if not exists ", "create table ")

    expected_ddl = {
        statement.split("(", 1)[0].split()[-1]: normalize_sql(statement)
        for statement in _SETTINGS_MIGRATION_STATEMENTS
        if statement.lstrip().casefold().startswith("create table")
    }
    for table, expected in expected_ddl.items():
        row = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone()
        if row is None or normalize_sql(str(row["sql"])) != expected:
            return False

    expected_index = "idx_chat_messages_conversation_id"
    if connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='index' AND name=?", (expected_index,)
    ).fetchone() is None:
        return False

    message_fks = connection.execute("PRAGMA foreign_key_list(chat_messages)").fetchall()
    feedback_fks = connection.execute("PRAGMA foreign_key_list(chat_message_feedback)").fetchall()
    if not any(
        row["table"] == "chat_conversations"
        and row["from"] == "conversation_id"
        and row["to"] == "id"
        and str(row["on_delete"]).upper() == "CASCADE"
        for row in message_fks
    ):
        return False
    if not any(
        row["table"] == "chat_messages"
        and row["from"] == "message_id"
        and row["to"] == "id"
        and str(row["on_delete"]).upper() == "CASCADE"
        for row in feedback_fks
    ):
        return False
    if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        return False
    if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
        return False
    return True


def initialize_conversation_store() -> None:
    """Create or safely adopt the known legacy Chat schema with checksummed history."""
    path = _default_path("CHAT_MODULE_DB_PATH", "chat.sqlite3")
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=30000")
    try:
        has_history = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (_SETTINGS_MIGRATION_TABLE,),
        ).fetchone() is not None
        tables = {
            str(row["name"]) for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        if not has_history and tables and not _legacy_conversation_schema_matches(conn):
            raise UntrackedConversationSchemaError(
                "Chat conversation database contains an unrecognized schema; no changes were made."
            )

        conn.execute("BEGIN IMMEDIATE")
        conn.execute(f"""CREATE TABLE IF NOT EXISTS {_SETTINGS_MIGRATION_TABLE} (
            version INTEGER PRIMARY KEY,
            migration_name TEXT NOT NULL,
            checksum TEXT NOT NULL,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        applied = {
            int(row["version"]): (str(row["migration_name"]), str(row["checksum"]))
            for row in conn.execute(
                f"SELECT version,migration_name,checksum FROM {_SETTINGS_MIGRATION_TABLE}"
            )
        }
        expected = (_SETTINGS_MIGRATION_NAME, _settings_checksum())
        if _SETTINGS_MIGRATION_VERSION in applied:
            if applied[_SETTINGS_MIGRATION_VERSION] != expected:
                raise ChatStorageError("Chat conversation migration checksum mismatch.")
        else:
            if applied:
                raise ChatStorageError("Chat conversation migration history is incomplete.")
            # A recognized legacy schema is adopted without rebuilding or rewriting rows.
            for statement in _SETTINGS_MIGRATION_STATEMENTS:
                conn.execute(statement)
            conn.execute(
                f"INSERT INTO {_SETTINGS_MIGRATION_TABLE}(version,migration_name,checksum) VALUES (?,?,?)",
                (_SETTINGS_MIGRATION_VERSION, _SETTINGS_MIGRATION_NAME, _settings_checksum()),
            )
        if not _legacy_conversation_schema_matches(conn):
            raise ChatStorageError("Chat conversation schema does not match its migration contract.")
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def _connect(path: Path) -> Iterator[sqlite3.Connection]:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 30000")
    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


@contextmanager
def _default_settings_connection():
    initialize_conversation_store()
    with _connect(_default_path("CHAT_MODULE_DB_PATH", "chat.sqlite3")) as connection:
        yield connection


def configure(*, settings_connection_factory: ConnectionFactory | None = None) -> None:
    """Optionally inject this module's conversation-store connection factory."""
    global _settings_factory
    _settings_factory = settings_connection_factory


def settings_connection():
    return (_settings_factory or _default_settings_connection)()
