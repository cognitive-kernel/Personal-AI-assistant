from __future__ import annotations

import sqlite3

import pytest

from chat.storage import (
    ChatStorageError,
    UntrackedConversationSchemaError,
    initialize_conversation_store,
)


def test_conversation_store_has_its_own_checksummed_migration_history(tmp_path, monkeypatch):
    path = tmp_path / "chat.sqlite3"
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(path))

    initialize_conversation_store()

    with sqlite3.connect(path) as connection:
        rows = connection.execute(
            "SELECT version, migration_name, checksum FROM chat_module_migrations"
        ).fetchall()
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

    assert len(rows) == 1
    assert rows[0][0] == 1
    assert rows[0][1] == "chat-conversation-history"
    assert len(rows[0][2]) == 64
    assert {
        "chat_conversations", "chat_messages", "chat_message_feedback",
        "chat_module_migrations",
    }.issubset(tables)


def test_conversation_store_adopts_exact_legacy_schema_without_rewriting_rows(tmp_path, monkeypatch):
    path = tmp_path / "legacy-chat.sqlite3"
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(path))
    with sqlite3.connect(path) as connection:
        connection.execute("""
            CREATE TABLE chat_conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.execute("""
            CREATE TABLE chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL REFERENCES chat_conversations(id) ON DELETE CASCADE,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
                content TEXT NOT NULL,
                task_id INTEGER UNIQUE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.execute("""
            CREATE TABLE chat_message_feedback (
                message_id INTEGER PRIMARY KEY REFERENCES chat_messages(id) ON DELETE CASCADE,
                rating INTEGER NOT NULL CHECK(rating IN (-1, 1)),
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.execute(
            "CREATE INDEX idx_chat_messages_conversation_id ON chat_messages(conversation_id, id)"
        )
        connection.execute(
            "INSERT INTO chat_conversations(id,title) VALUES (7,'preserved')"
        )
        connection.execute(
            "INSERT INTO chat_messages(id,conversation_id,role,content) VALUES (9,7,'user','keep me')"
        )

    initialize_conversation_store()

    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT id,title FROM chat_conversations"
        ).fetchall() == [(7, "preserved")]
        assert connection.execute(
            "SELECT id,conversation_id,content FROM chat_messages"
        ).fetchall() == [(9, 7, "keep me")]
        assert connection.execute(
            "SELECT version FROM chat_module_migrations"
        ).fetchall() == [(1,)]


def test_conversation_store_fails_closed_on_unknown_schema(tmp_path, monkeypatch):
    path = tmp_path / "unknown-chat.sqlite3"
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(path))
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE unrelated(id INTEGER PRIMARY KEY)")

    with pytest.raises(UntrackedConversationSchemaError, match="unrecognized schema"):
        initialize_conversation_store()

    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='unrelated'"
        ).fetchone() is not None
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='chat_module_migrations'"
        ).fetchone() is None


def test_conversation_store_rejects_migration_checksum_tampering(tmp_path, monkeypatch):
    path = tmp_path / "tampered-chat.sqlite3"
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(path))
    initialize_conversation_store()
    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE chat_module_migrations SET checksum=? WHERE version=1",
            ("0" * 64,),
        )

    with pytest.raises(ChatStorageError, match="checksum mismatch"):
        initialize_conversation_store()


def test_conversation_store_rejects_legacy_schema_with_weakened_constraints(tmp_path, monkeypatch):
    path = tmp_path / "weakened-chat.sqlite3"
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(path))
    with sqlite3.connect(path) as connection:
        connection.execute("""
            CREATE TABLE chat_conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.execute("""
            CREATE TABLE chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER,
                role TEXT,
                content TEXT,
                task_id INTEGER,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.execute("""
            CREATE TABLE chat_message_feedback (
                message_id INTEGER PRIMARY KEY,
                rating INTEGER,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

    with pytest.raises(UntrackedConversationSchemaError, match="unrecognized schema"):
        initialize_conversation_store()

    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='chat_module_migrations'"
        ).fetchone() is None
