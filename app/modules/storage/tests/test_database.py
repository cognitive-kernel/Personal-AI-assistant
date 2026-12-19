import sqlite3

import pytest

from storage.database import (
    Migration,
    StorageDatabaseError,
    UntrackedStorageSchemaError,
    connection,
    initialize_store,
)


def test_storage_database_runs_owned_migrations(tmp_path, monkeypatch):
    path = tmp_path / "storage.sqlite3"
    monkeypatch.setenv("STORAGE_DB_PATH", str(path))
    migrations = (
        Migration(1, "storage-catalog", ("CREATE TABLE catalog (id INTEGER PRIMARY KEY)",)),
    )
    initialize_store(migrations)
    initialize_store(migrations)
    with connection() as conn:
        assert conn.execute(
            "SELECT version FROM storage_module_migrations"
        ).fetchone()["version"] == 1
        assert conn.execute("SELECT COUNT(*) FROM catalog").fetchone()[0] == 0
    assert path.is_file()


def test_storage_database_rejects_untracked_schema_and_views(tmp_path, monkeypatch):
    path = tmp_path / "untracked.sqlite3"
    monkeypatch.setenv("STORAGE_DB_PATH", str(path))
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE unrelated (id INTEGER)")
    conn.execute("CREATE VIEW unrelated_view AS SELECT id FROM unrelated")
    conn.commit()
    conn.close()
    with pytest.raises(UntrackedStorageSchemaError):
        initialize_store()
    conn = sqlite3.connect(path)
    objects = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
        )
    }
    conn.close()
    assert objects == {"unrelated", "unrelated_view"}


def test_storage_migration_checksum_is_verified(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_DB_PATH", str(tmp_path / "checksum.sqlite3"))
    initialize_store((Migration(1, "one", ("CREATE TABLE a (id INTEGER)",)),))
    with pytest.raises(StorageDatabaseError, match="checksum mismatch"):
        initialize_store((Migration(1, "one", ("CREATE TABLE a (id INTEGER,x TEXT)",)),))


def test_storage_database_rejects_schema_drift(tmp_path, monkeypatch):
    path = tmp_path / "drift.sqlite3"
    monkeypatch.setenv("STORAGE_DB_PATH", str(path))
    migrations = (Migration(1, "one", ("CREATE TABLE a (id INTEGER)",)),)
    initialize_store(migrations)
    conn = sqlite3.connect(path)
    conn.execute("ALTER TABLE a ADD COLUMN unexpected TEXT")
    conn.commit()
    conn.close()
    with pytest.raises(StorageDatabaseError, match="schema does not match"):
        initialize_store(migrations)


def test_storage_database_rejects_future_migration_history(tmp_path, monkeypatch):
    path = tmp_path / "future.sqlite3"
    monkeypatch.setenv("STORAGE_DB_PATH", str(path))
    migrations = (Migration(1, "one", ("CREATE TABLE a (id INTEGER)",)),)
    initialize_store(migrations)
    conn = sqlite3.connect(path)
    conn.execute("UPDATE storage_module_migrations SET version=2 WHERE version=1")
    conn.commit()
    conn.close()
    with pytest.raises(StorageDatabaseError, match="incomplete or unordered"):
        initialize_store(migrations)



def test_storage_database_backs_up_committed_rows_before_upgrade(tmp_path, monkeypatch):
    path = tmp_path / "storage.sqlite3"
    monkeypatch.setenv("STORAGE_DB_PATH", str(path))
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

    backups = list(tmp_path.glob("storage.sqlite3.pre-migration-*.bak"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as backup:
        assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert backup.execute("SELECT value FROM preserved_rows").fetchone()[0] == "keep-me"
        assert "upgraded" not in {
            row[1] for row in backup.execute("PRAGMA table_info(preserved_rows)")
        }


def test_storage_schema_version_zero_has_no_registered_catalog_migrations(tmp_path, monkeypatch):
    path = tmp_path / "empty-schema.sqlite3"
    monkeypatch.setenv("STORAGE_DB_PATH", str(path))
    initialize_store()
    with connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM storage_module_migrations").fetchone()[0] == 0
        tables = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
    assert tables == {"storage_module_migrations"}
