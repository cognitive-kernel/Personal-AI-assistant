import sqlite3

import pytest

from cloud_quota.database import (
    Migration, ModuleDatabaseError, UntrackedSchemaError,
    connection, database_path, initialize_store,
)


def test_cloud_quota_owns_a_separate_versioned_database(tmp_path, monkeypatch):
    path = tmp_path / "cloud_quota.sqlite3"
    monkeypatch.setenv("CLOUD_QUOTA_DB_PATH", str(path))
    migrations = (Migration(1, "cloud_quota-initial", (
        "CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",
    )),)
    initialize_store(migrations)
    with connection() as conn:
        conn.execute("INSERT INTO module_probe(value) VALUES ('owned')")
        assert conn.execute("SELECT value FROM module_probe").fetchone()["value"] == "owned"
        assert conn.execute("SELECT version FROM module_schema_migrations").fetchone()["version"] == 1
    assert path.is_file()


def test_cloud_quota_database_rejects_untracked_schema_without_mutation(tmp_path, monkeypatch):
    path = tmp_path / "untracked.sqlite3"
    monkeypatch.setenv("CLOUD_QUOTA_DB_PATH", str(path))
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


def test_cloud_quota_database_rejects_changed_migration_checksum(tmp_path, monkeypatch):
    monkeypatch.setenv("CLOUD_QUOTA_DB_PATH", str(tmp_path / "checksum.sqlite3"))
    initialize_store((Migration(1, "cloud_quota-initial", ("CREATE TABLE sample (id INTEGER)",)),))
    with pytest.raises(ModuleDatabaseError, match="checksum mismatch"):
        initialize_store((Migration(1, "cloud_quota-initial", ("CREATE TABLE sample (id INTEGER, value TEXT)",)),))


def test_cloud_quota_default_database_path_is_module_scoped(monkeypatch):
    monkeypatch.delenv("CLOUD_QUOTA_DB_PATH", raising=False)
    assert database_path().name == "cloud_quota.sqlite3"

@pytest.mark.parametrize(
    "tamper_sql",
    [
        "ALTER TABLE module_schema_migrations ADD COLUMN unexpected TEXT",
        "CREATE INDEX unexpected_migration_index ON module_schema_migrations(checksum)",
        (
            "CREATE TRIGGER unexpected_migration_trigger "
            "AFTER INSERT ON module_schema_migrations BEGIN SELECT 1; END"
        ),
    ],
)
def test_cloud_quota_database_rejects_migration_ledger_drift(
    tmp_path, monkeypatch, tamper_sql
):
    path = tmp_path / "ledger-drift.sqlite3"
    monkeypatch.setenv("CLOUD_QUOTA_DB_PATH", str(path))
    migration = Migration(
        1,
        "cloud_quota-initial",
        ("CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",),
    )
    initialize_store((migration,))
    with sqlite3.connect(path) as conn:
        conn.execute(tamper_sql)

    with pytest.raises(ModuleDatabaseError, match="history schema is incompatible"):
        initialize_store((migration,))


def test_cloud_quota_database_rejects_owned_schema_drift(tmp_path, monkeypatch):
    path = tmp_path / "schema-drift.sqlite3"
    monkeypatch.setenv("CLOUD_QUOTA_DB_PATH", str(path))
    migration = Migration(
        1,
        "cloud_quota-initial",
        ("CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",),
    )
    initialize_store((migration,))
    with sqlite3.connect(path) as conn:
        conn.execute("ALTER TABLE module_probe ADD COLUMN unexpected TEXT")

    with pytest.raises(ModuleDatabaseError, match="schema does not match"):
        initialize_store((migration,))


def test_cloud_quota_failed_migration_rolls_back_schema_and_history(
    tmp_path, monkeypatch
):
    path = tmp_path / "rollback.sqlite3"
    monkeypatch.setenv("CLOUD_QUOTA_DB_PATH", str(path))
    broken = Migration(
        1,
        "cloud_quota-broken",
        (
            "CREATE TABLE transient_probe (id INTEGER PRIMARY KEY)",
            "INSERT INTO missing_table(value) VALUES ('must roll back')",
        ),
    )

    with pytest.raises(sqlite3.OperationalError, match="no such table"):
        initialize_store((broken,))

    with sqlite3.connect(path) as conn:
        objects = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
            )
        }
    assert objects == set()

    valid = Migration(
        1,
        "cloud_quota-initial",
        ("CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",),
    )
    initialize_store((valid,))
    with connection() as conn:
        assert conn.execute(
            "SELECT version FROM module_schema_migrations"
        ).fetchone()["version"] == 1
        assert conn.execute("SELECT COUNT(*) FROM module_probe").fetchone()[0] == 0


def test_cloud_quota_database_rejects_incomplete_migration_history(
    tmp_path, monkeypatch
):
    path = tmp_path / "history-gap.sqlite3"
    monkeypatch.setenv("CLOUD_QUOTA_DB_PATH", str(path))
    migration = Migration(
        1,
        "cloud_quota-initial",
        ("CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",),
    )
    initialize_store((migration,))
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE module_schema_migrations SET version=2 WHERE version=1")

    with pytest.raises(ModuleDatabaseError, match="incomplete or unordered"):
        initialize_store((migration,))

