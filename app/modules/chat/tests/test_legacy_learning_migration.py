from __future__ import annotations

import sqlite3

import pytest

from chat import migrate_legacy_learning_audit
from chat.infrastructure.database import ChatAuditDatabaseError, connection


def _legacy_learning_database(path, *, version=50, valid=True):
    with sqlite3.connect(path) as source:
        source.execute(
            "CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY, name TEXT, checksum TEXT)"
        )
        source.execute(
            "INSERT INTO schema_migrations(version,name,checksum) VALUES (?,?,?)",
            (version, "chat-audit-before-cutover", "reviewed"),
        )
        if valid:
            source.execute(
                """CREATE TABLE chat_research_runs(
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
                )"""
            )
            source.execute(
                """INSERT INTO chat_research_runs(
                    id,query_sha256,answer_sha256,route,source_count,sources_json,
                    review_status,review_summary_json,memory_refs_json,duration_ms,created_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    8,
                    "a" * 64,
                    "b" * 64,
                    "technical_research",
                    1,
                    "[]",
                    "passed_model_assisted",
                    "{}",
                    "[]",
                    10,
                    "2026-01-03T10:00:00Z",
                ),
            )
            source.execute(
                "UPDATE sqlite_sequence SET seq=13 WHERE name='chat_research_runs'"
            )


def test_chat_module_imports_legacy_learning_audit_read_only_idempotently_and_preserves_sequence(
    tmp_path, monkeypatch
):
    source_path = tmp_path / "legacy-learning.sqlite3"
    target_path = tmp_path / "chat-audit.sqlite3"
    _legacy_learning_database(source_path)
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(target_path))

    assert migrate_legacy_learning_audit(source_path) == 1
    assert migrate_legacy_learning_audit(source_path) == 1

    with sqlite3.connect(source_path) as source:
        assert source.execute("SELECT COUNT(*) FROM chat_research_runs").fetchone()[0] == 1
        assert source.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] == 50

    with connection() as destination:
        row = destination.execute(
            "SELECT id,query_sha256,review_status,duration_ms FROM chat_research_runs"
        ).fetchone()
        assert tuple(row) == (8, "a" * 64, "passed_model_assisted", 10)
        assert destination.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='chat_research_runs'"
        ).fetchone()[0] == 13


def test_chat_module_rejects_unknown_legacy_learning_audit_schema_without_mutation(
    tmp_path, monkeypatch
):
    source_path = tmp_path / "unknown-learning.sqlite3"
    target_path = tmp_path / "chat-audit.sqlite3"
    with sqlite3.connect(source_path) as source:
        source.execute(
            "CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY)"
        )
        source.execute("INSERT INTO schema_migrations(version) VALUES (50)")
        source.execute("CREATE TABLE chat_research_runs(id INTEGER PRIMARY KEY, payload TEXT)")
        source.execute("INSERT INTO chat_research_runs VALUES (8, 'untouched')")
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(target_path))

    with pytest.raises(ChatAuditDatabaseError, match="reviewed module-owned schema"):
        migrate_legacy_learning_audit(source_path)

    with sqlite3.connect(source_path) as source:
        assert tuple(source.execute("SELECT * FROM chat_research_runs").fetchone()) == (8, "untouched")
    assert not target_path.exists()


def test_chat_module_rejects_audit_table_that_survived_retirement_version(tmp_path, monkeypatch):
    source_path = tmp_path / "retired-learning.sqlite3"
    target_path = tmp_path / "chat-audit.sqlite3"
    _legacy_learning_database(source_path, version=51)
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(target_path))

    with pytest.raises(ChatAuditDatabaseError, match="after its registered retirement version"):
        migrate_legacy_learning_audit(source_path)

    with sqlite3.connect(source_path) as source:
        assert source.execute("SELECT COUNT(*) FROM chat_research_runs").fetchone()[0] == 1
    assert not target_path.exists()


def test_chat_module_legacy_audit_migration_is_noop_when_source_table_is_absent(tmp_path, monkeypatch):
    source_path = tmp_path / "learning-without-chat-audit.sqlite3"
    target_path = tmp_path / "chat-audit.sqlite3"
    with sqlite3.connect(source_path) as source:
        source.execute("CREATE TABLE unrelated(id INTEGER PRIMARY KEY)")
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(target_path))

    assert migrate_legacy_learning_audit(source_path) == 0
    assert not target_path.exists()
