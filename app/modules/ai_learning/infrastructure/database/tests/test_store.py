import sqlite3

import pytest

from app.modules.ai_learning.infrastructure.database.store import (
    StoreSchemaError, connection, connect, initialize_store,
)


def test_store_uses_module_specific_path_and_applies_versioned_schema(tmp_path, monkeypatch):
    path = tmp_path / "module-ai-learning.sqlite3"
    monkeypatch.setenv("AI_LEARNING_DB_PATH", str(path))
    initialize_store()
    with connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM ai_learning_migrations").fetchone()[0] == 7
        assert conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='courses'").fetchone() is not None
    assert path.is_file()


def test_store_rejects_untracked_existing_schema_without_mutation(tmp_path, monkeypatch):
    path = tmp_path / "untracked.sqlite3"
    monkeypatch.setenv("AI_LEARNING_DB_PATH", str(path))
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE unknown_table (id INTEGER PRIMARY KEY)")
    conn.commit()
    conn.close()
    with pytest.raises(StoreSchemaError, match='no migration history'):
        initialize_store()
    conn = sqlite3.connect(path)
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert tables == {"unknown_table"}


def test_store_connection_is_closed_after_context(tmp_path, monkeypatch):
    monkeypatch.setenv("AI_LEARNING_DB_PATH", str(tmp_path / "closed.sqlite3"))
    with connection() as conn:
        raw = conn
        conn.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY)")
    with pytest.raises(sqlite3.ProgrammingError):
        raw.execute("SELECT 1")