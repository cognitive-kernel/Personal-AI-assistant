import sqlite3

import pytest

from platform_module.database import (
    Migration,
    ModuleDatabaseError,
    UntrackedSchemaError,
    connection,
    database_path,
    initialize_store,
)


def test_platform_adapters_database_is_private_and_versioned(tmp_path, monkeypatch):
    path = tmp_path / "platform_adapters.sqlite3"
    monkeypatch.setenv("PLATFORM_ADAPTERS_DB_PATH", str(path))
    initialize_store((Migration(1, "platform_adapters-initial", (
        "CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",
    )),))
    with connection() as conn:
        conn.execute("INSERT INTO module_probe(value) VALUES ('owned')")
        assert conn.execute("SELECT value FROM module_probe").fetchone()["value"] == "owned"
        assert conn.execute("SELECT version FROM module_schema_migrations").fetchone()["version"] == 1
    assert path.is_file()


def test_platform_adapters_database_fails_closed_on_untracked_schema(tmp_path, monkeypatch):
    path = tmp_path / "unknown.sqlite3"
    monkeypatch.setenv("PLATFORM_ADAPTERS_DB_PATH", str(path))
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE foreign_schema (id INTEGER)")
    conn.commit()
    conn.close()
    with pytest.raises(UntrackedSchemaError):
        initialize_store()
    conn = sqlite3.connect(path)
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert tables == {"foreign_schema"}


def test_platform_adapters_migration_checksum_is_enforced(tmp_path, monkeypatch):
    monkeypatch.setenv("PLATFORM_ADAPTERS_DB_PATH", str(tmp_path / "checksum.sqlite3"))
    initialize_store((Migration(1, "platform_adapters-initial", (
        "CREATE TABLE sample (id INTEGER)",
    )),))
    with pytest.raises(ModuleDatabaseError, match="checksum mismatch"):
        initialize_store((Migration(1, "platform_adapters-initial", (
            "CREATE TABLE sample (id INTEGER, value TEXT)",
        )),))


def test_platform_adapters_rejects_applied_schema_when_package_has_no_migrations(tmp_path, monkeypatch):
    monkeypatch.setenv("PLATFORM_ADAPTERS_DB_PATH", str(tmp_path / "future-schema.sqlite3"))
    initialize_store((Migration(1, "platform_adapters-initial", (
        "CREATE TABLE module_probe (id INTEGER PRIMARY KEY)",
    )),))

    with pytest.raises(ModuleDatabaseError, match="newer than this module package"):
        initialize_store()


def test_platform_adapters_default_path_is_module_scoped(monkeypatch):
    monkeypatch.delenv("PLATFORM_ADAPTERS_DB_PATH", raising=False)
    assert database_path().name == "platform_adapters.sqlite3"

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
def test_platform_adapters_rejects_migration_ledger_schema_drift(
    tmp_path, monkeypatch, tamper_sql
):
    path = tmp_path / "ledger-drift.sqlite3"
    monkeypatch.setenv("PLATFORM_ADAPTERS_DB_PATH", str(path))
    initialize_store(
        (Migration(1, "platform_adapters-initial", (
            "CREATE TABLE module_probe (id INTEGER PRIMARY KEY)",
        )),)
    )
    with sqlite3.connect(path) as conn:
        conn.execute(tamper_sql)

    with pytest.raises(
        ModuleDatabaseError, match="migration history schema is incompatible"
    ):
        initialize_store(
            (Migration(1, "platform_adapters-initial", (
                "CREATE TABLE module_probe (id INTEGER PRIMARY KEY)",
            )),)
        )
