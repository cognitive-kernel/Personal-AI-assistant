import sqlite3

import pytest

from engineering_module.database import (
    Migration, ModuleDatabaseError, UntrackedSchemaError,
    connection, database_path, initialize_store,
)


def test_autonomous_engineering_owns_a_separate_versioned_database(tmp_path, monkeypatch):
    path = tmp_path / "autonomous_engineering.sqlite3"
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_DB_PATH", str(path))
    migrations = (Migration(1, "autonomous_engineering-initial", (
        "CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",
    )),)
    initialize_store(migrations)
    with connection() as conn:
        conn.execute("INSERT INTO module_probe(value) VALUES ('owned')")
        assert conn.execute("SELECT value FROM module_probe").fetchone()["value"] == "owned"
        assert conn.execute("SELECT version FROM module_schema_migrations").fetchone()["version"] == 1
    assert path.is_file()


def test_autonomous_engineering_database_rejects_untracked_schema_without_mutation(tmp_path, monkeypatch):
    path = tmp_path / "untracked.sqlite3"
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_DB_PATH", str(path))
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


def test_autonomous_engineering_database_rejects_changed_migration_checksum(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_DB_PATH", str(tmp_path / "checksum.sqlite3"))
    initialize_store((Migration(1, "autonomous_engineering-initial", ("CREATE TABLE sample (id INTEGER)",)),))
    with pytest.raises(ModuleDatabaseError, match="checksum mismatch"):
        initialize_store((Migration(1, "autonomous_engineering-initial", ("CREATE TABLE sample (id INTEGER, value TEXT)",)),))


def test_autonomous_engineering_default_database_path_is_module_scoped(monkeypatch):
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_DB_PATH", raising=False)
    assert database_path().name == "autonomous_engineering.sqlite3"


def test_autonomous_engineering_schema_version_zero_has_no_registered_migrations(tmp_path, monkeypatch):
    path = tmp_path / "empty-schema.sqlite3"
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_DB_PATH", str(path))
    initialize_store()
    with connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM module_schema_migrations").fetchone()[0] == 0
        tables = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
    assert tables == {"module_schema_migrations"}
