from __future__ import annotations

import sqlite3

import pytest

from chat.storage import (
    ChatStorageError,
    UntrackedConversationSchemaError,
    initialize_conversation_store,
    migrate_legacy_conversation_store,
)
from chat.infrastructure import storage as storage_module


def test_conversation_store_has_its_own_checksummed_migration_history(tmp_path, monkeypatch):
    path = tmp_path / "chat.sqlite3"
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(path))

    initialize_conversation_store()

    with sqlite3.connect(path) as connection:
        rows = connection.execute(
            "SELECT version, migration_name, checksum FROM chat_module_migrations ORDER BY version"
        ).fetchall()
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

    assert [row[0] for row in rows] == [1, 2]
    assert rows[0][1] == "chat-conversation-history"
    assert rows[1][1] == "legacy-settings-import-ledger-v1"
    assert all(len(row[2]) == 64 for row in rows)
    assert {
        "chat_conversations", "chat_messages", "chat_message_feedback",
        "chat_module_migrations", "chat_legacy_imports",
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
            "SELECT version FROM chat_module_migrations ORDER BY version"
        ).fetchall() == [(1,), (2,)]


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


def _create_legacy_host_settings_db(path, *, include_rows=True):
    with sqlite3.connect(path) as connection:
        for statement in (
            """CREATE TABLE chat_conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL DEFAULT 'گفتگوی جدید',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL REFERENCES chat_conversations(id) ON DELETE CASCADE,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                task_id INTEGER UNIQUE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE chat_message_feedback (
                message_id INTEGER PRIMARY KEY REFERENCES chat_messages(id) ON DELETE CASCADE,
                rating INTEGER NOT NULL CHECK(rating IN (-1, 1)),
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_chat_messages_conversation_id ON chat_messages(conversation_id, id)",
            "CREATE INDEX idx_chat_conversations_updated_at ON chat_conversations(updated_at DESC, id DESC)",
        ):
            connection.execute(statement)
        connection.execute(
            "CREATE TABLE settings(key TEXT PRIMARY KEY, value_json TEXT NOT NULL, updated_at TEXT)"
        )
        connection.execute(
            "INSERT INTO settings(key,value_json) VALUES ('theme','\"dark\"')"
        )
        connection.execute(
            "CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY, name TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO schema_migrations(version,name) VALUES (7,'settings-current')"
        )
        if include_rows:
            connection.execute(
                """INSERT INTO chat_conversations(
                    id,title,created_at,updated_at
                ) VALUES (7,'legacy conversation','2026-01-01','2026-01-02')"""
            )
            connection.execute(
                """INSERT INTO chat_messages(
                    id,conversation_id,role,content,task_id,created_at
                ) VALUES (9,7,'assistant','legacy answer',77,'2026-01-02')"""
            )
            connection.execute(
                """INSERT INTO chat_message_feedback(message_id,rating,updated_at)
                   VALUES (9,1,'2026-01-03')"""
            )
            connection.execute(
                "UPDATE sqlite_sequence SET seq=20 WHERE name='chat_conversations'"
            )
            connection.execute(
                "UPDATE sqlite_sequence SET seq=30 WHERE name='chat_messages'"
            )


def test_legacy_host_settings_rows_are_imported_read_only_with_checksums(tmp_path, monkeypatch):
    source = tmp_path / "settings.db"
    target = tmp_path / "private-chat.sqlite3"
    _create_legacy_host_settings_db(source)
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(target))
    monkeypatch.setenv("CHAT_LEGACY_DB_PATH", str(source))

    assert migrate_legacy_conversation_store() is True

    with sqlite3.connect(target) as connection:
        assert connection.execute(
            "SELECT id,title FROM chat_conversations"
        ).fetchall() == [(7, "legacy conversation")]
        assert connection.execute(
            "SELECT id,conversation_id,content,task_id FROM chat_messages"
        ).fetchall() == [(9, 7, "legacy answer", 77)]
        assert connection.execute(
            "SELECT message_id,rating FROM chat_message_feedback"
        ).fetchall() == [(9, 1)]
        assert connection.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='chat_conversations'"
        ).fetchone() == (20,)
        assert connection.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='chat_messages'"
        ).fetchone() == (30,)
        ledger = connection.execute(
            """SELECT contract_version,source_schema_version,table_name,row_count,
                      length(row_sha256),sequence_value
               FROM chat_legacy_imports ORDER BY table_name"""
        ).fetchall()
    assert len(ledger) == 3
    assert all(row[0] == 1 and row[1] == 7 and row[4] == 64 for row in ledger)

    # The source settings database and its Chat rows remain untouched.
    with sqlite3.connect(source) as connection:
        assert connection.execute(
            "SELECT value_json FROM settings WHERE key='theme'"
        ).fetchone() == ('"dark"',)
        assert connection.execute("SELECT id FROM chat_conversations").fetchall() == [(7,)]
        assert connection.execute("SELECT id FROM chat_messages").fetchall() == [(9,)]

    # Repeated startup is idempotent and does not duplicate rows.
    assert migrate_legacy_conversation_store() is False
    with sqlite3.connect(target) as connection:
        assert connection.execute("SELECT COUNT(*) FROM chat_messages").fetchone() == (1,)


def test_legacy_import_fails_closed_for_partial_schema(tmp_path, monkeypatch):
    source = tmp_path / "partial-settings.db"
    target = tmp_path / "private-chat.sqlite3"
    with sqlite3.connect(source) as connection:
        connection.execute(
            "CREATE TABLE chat_conversations(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        connection.execute(
            "INSERT INTO chat_conversations(id,title) VALUES (4,'must remain')"
        )
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(target))
    monkeypatch.setenv("CHAT_LEGACY_DB_PATH", str(source))

    with pytest.raises(UntrackedConversationSchemaError, match="unrecognized Chat schema"):
        migrate_legacy_conversation_store()

    assert not target.exists()
    with sqlite3.connect(source) as connection:
        assert connection.execute(
            "SELECT id,title FROM chat_conversations"
        ).fetchall() == [(4, "must remain")]


def test_legacy_import_refuses_to_merge_nonempty_private_store(tmp_path, monkeypatch):
    source = tmp_path / "settings.db"
    target = tmp_path / "private-chat.sqlite3"
    _create_legacy_host_settings_db(source)
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(target))
    monkeypatch.setenv("CHAT_LEGACY_DB_PATH", str(source))
    initialize_conversation_store()
    with sqlite3.connect(target) as connection:
        connection.execute(
            "INSERT INTO chat_conversations(id,title) VALUES (100,'private row')"
        )

    with pytest.raises(ChatStorageError, match="refusing an unsafe legacy merge"):
        migrate_legacy_conversation_store()

    with sqlite3.connect(target) as connection:
        assert connection.execute(
            "SELECT id,title FROM chat_conversations"
        ).fetchall() == [(100, "private row")]
        assert connection.execute(
            "SELECT COUNT(*) FROM chat_legacy_imports"
        ).fetchone() == (0,)
    with sqlite3.connect(source) as connection:
        assert connection.execute(
            "SELECT id,title FROM chat_conversations"
        ).fetchall() == [(7, "legacy conversation")]
