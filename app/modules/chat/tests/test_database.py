import sqlite3

import pytest

from chat import database


def test_exact_legacy_audit_schema_is_adopted_without_data_loss(tmp_path, monkeypatch):
    path = tmp_path / "legacy-chat-audit.sqlite3"
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(path))
    with sqlite3.connect(path) as connection:
        connection.execute(
            """CREATE TABLE chat_research_runs (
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
        connection.execute(
            """INSERT INTO chat_research_runs(
                id,query_sha256,answer_sha256,route,source_count,sources_json,
                review_status,memory_refs_json,duration_ms
            ) VALUES (?,?,?,?,?,?,?,?,?)""",
            (8,"a" * 64,"b" * 64,"technical_research",0,"[]","passed_model_assisted","[]",10),
        )

    database.initialize_store()
    with database.connection() as connection:
        assert tuple(connection.execute(
            "SELECT query_sha256,review_status,duration_ms FROM chat_research_runs"
        ).fetchone()) == ("a" * 64,"passed_model_assisted",10)
        assert connection.execute(
            "SELECT MAX(version) FROM module_schema_migrations"
        ).fetchone()[0] == 2
        assert connection.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='chat_research_runs'"
        ).fetchone()[0] == 8


def test_unrecognized_legacy_audit_schema_fails_closed(tmp_path, monkeypatch):
    path = tmp_path / "unrecognized.sqlite3"
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(path))
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE unrelated (id INTEGER)")
    with pytest.raises(database.UntrackedSchemaError):
        database.initialize_store()
