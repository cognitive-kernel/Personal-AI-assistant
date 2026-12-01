import sqlite3
from pathlib import Path
import sys

import pytest

_MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(_MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MODULE_ROOT))

from knowledge.database import (
    Migration, ModuleDatabaseError, UntrackedSchemaError,
    connection, database_path, initialize_store,
)


def test_knowledge_owns_a_separate_versioned_database(tmp_path, monkeypatch):
    path = tmp_path / "knowledge.sqlite3"
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(path))
    migrations = (Migration(1, "knowledge-initial", (
        "CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",
    )),)
    initialize_store(migrations)
    with connection() as conn:
        conn.execute("INSERT INTO module_probe(value) VALUES ('owned')")
        assert conn.execute("SELECT value FROM module_probe").fetchone()["value"] == "owned"
        assert conn.execute("SELECT version FROM module_schema_migrations").fetchone()["version"] == 1
    assert path.is_file()


def test_knowledge_database_rejects_untracked_schema_without_mutation(tmp_path, monkeypatch):
    path = tmp_path / "untracked.sqlite3"
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(path))
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE foreign_schema (id INTEGER PRIMARY KEY)")
    conn.commit()
    conn.close()
    with pytest.raises(UntrackedSchemaError):
        initialize_store()
    conn = sqlite3.connect(path)
    tables = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )}
    conn.close()
    assert tables == {"foreign_schema"}


def test_knowledge_database_rejects_changed_migration_checksum(tmp_path, monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(tmp_path / "checksum.sqlite3"))
    initialize_store((Migration(1, "knowledge-initial", ("CREATE TABLE sample (id INTEGER)",)),))
    with pytest.raises(ModuleDatabaseError, match="checksum mismatch"):
        initialize_store((Migration(1, "knowledge-initial", ("CREATE TABLE sample (id INTEGER, value TEXT)",)),))


def test_knowledge_default_database_path_is_module_scoped(monkeypatch):
    monkeypatch.delenv("KNOWLEDGE_DB_PATH", raising=False)
    assert database_path().name == "knowledge.sqlite3"



def test_knowledge_database_rejects_schema_drift(tmp_path, monkeypatch):
    path = tmp_path / "drift.sqlite3"
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(path))
    migrations = (Migration(1, "one", ("CREATE TABLE sample (id INTEGER)",)),)
    initialize_store(migrations)
    conn = sqlite3.connect(path)
    conn.execute("ALTER TABLE sample ADD COLUMN unexpected TEXT")
    conn.commit()
    conn.close()
    with pytest.raises(ModuleDatabaseError, match="schema does not match"):
        initialize_store(migrations)


def test_knowledge_database_rejects_future_migration_history(tmp_path, monkeypatch):
    path = tmp_path / "future.sqlite3"
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(path))
    migrations = (Migration(1, "one", ("CREATE TABLE sample (id INTEGER)",)),)
    initialize_store(migrations)
    conn = sqlite3.connect(path)
    conn.execute("UPDATE module_schema_migrations SET version=2 WHERE version=1")
    conn.commit()
    conn.close()
    with pytest.raises(ModuleDatabaseError, match="incomplete or unordered"):
        initialize_store(migrations)



def test_knowledge_database_backs_up_committed_rows_before_upgrade(tmp_path, monkeypatch):
    path = tmp_path / "knowledge.sqlite3"
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(path))
    migrations_v1 = (
        Migration(1, "backup-v1", (
            "CREATE TABLE preserved_rows (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",
        )),
    )
    initialize_store(migrations_v1)
    with connection() as conn:
        conn.execute("INSERT INTO preserved_rows(value) VALUES ('keep-me')")

    migrations_v2 = migrations_v1 + (
        Migration(2, "backup-v2", (
            "ALTER TABLE preserved_rows ADD COLUMN upgraded TEXT",
        )),
    )
    initialize_store(migrations_v2)

    backups = list(tmp_path.glob("knowledge.sqlite3.pre-migration-*.bak"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as backup:
        assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert backup.execute("SELECT value FROM preserved_rows").fetchone()[0] == "keep-me"
        assert "upgraded" not in {
            row[1] for row in backup.execute("PRAGMA table_info(preserved_rows)")
        }
