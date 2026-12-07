from __future__ import annotations

import sqlite3

from learning_module.infrastructure.legacy_candidates_migration import (
    migrate_legacy_chat_candidates,
)


_SCHEMA = """
CREATE TABLE learning_chat_candidates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL CHECK(conversation_id > 0),
    message_id INTEGER NOT NULL CHECK(message_id > 0),
    user_message_id INTEGER NOT NULL CHECK(user_message_id > 0),
    task_id INTEGER,
    source_kind TEXT NOT NULL CHECK(source_kind IN ('chat_answer','research_answer')),
    topic_hint TEXT NOT NULL CHECK(length(trim(topic_hint)) BETWEEN 1 AND 300),
    content TEXT NOT NULL CHECK(length(trim(content)) > 0),
    content_sha256 TEXT NOT NULL CHECK(length(content_sha256) = 64),
    provenance_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'unverified'
        CHECK(status IN ('unverified','reviewed','promoted','dismissed')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(conversation_id, message_id)
)
"""


def test_legacy_chat_candidate_migration_is_idempotent_and_non_destructive(tmp_path, monkeypatch):
    source = tmp_path / "legacy.sqlite3"
    target = tmp_path / "module.sqlite3"
    monkeypatch.setenv("LEARNING_MODULE_DB_PATH", str(target))
    with sqlite3.connect(source) as connection:
        connection.execute(_SCHEMA)
        connection.execute(
            """INSERT INTO learning_chat_candidates(
                   id, conversation_id, message_id, user_message_id, task_id,
                   source_kind, topic_hint, content, content_sha256, provenance_json,
                   status, created_at, updated_at
               ) VALUES (7, 1, 2, 1, NULL, 'chat_answer', 'topic', 'answer', ?, '{}',
                         'unverified', '2026-12-03T10:00:00Z', '2026-12-03T10:00:00Z')""",
            ("a" * 64,),
        )
    first = migrate_legacy_chat_candidates(source)
    second = migrate_legacy_chat_candidates(source)
    assert first == {"status": "verified", "copied": 1, "verified": 1}
    assert second == {"status": "verified", "copied": 0, "verified": 1}
    with sqlite3.connect(source) as connection:
        assert connection.execute("SELECT COUNT(*) FROM learning_chat_candidates").fetchone()[0] == 1
    with sqlite3.connect(target) as connection:
        assert connection.execute("SELECT id, content FROM learning_chat_candidates").fetchone() == (7, "answer")


def test_public_candidates_api_exports_module_owned_legacy_migration():
    from app.modules.learning.api.candidates import migrate_legacy_candidates

    assert callable(migrate_legacy_candidates)
