import sqlite3

import pytest

from research.database import (
    Migration,
    ModuleDatabaseError,
    UntrackedSchemaError,
    connection,
    database_path,
    initialize_store,
)


_INITIAL = Migration(
    1,
    "research-initial",
    ("CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",),
)


def test_research_database_is_private_and_versioned(tmp_path, monkeypatch):
    path = tmp_path / "research.sqlite3"
    monkeypatch.setenv("RESEARCH_DB_PATH", str(path))
    initialize_store((_INITIAL,))
    initialize_store((_INITIAL,))
    with connection() as conn:
        conn.execute("INSERT INTO module_probe(value) VALUES ('owned')")
        assert conn.execute(
            "SELECT value FROM module_probe"
        ).fetchone()["value"] == "owned"
        assert conn.execute(
            "SELECT version FROM module_schema_migrations"
        ).fetchone()["version"] == 1
    assert path.is_file()


def test_research_database_fails_closed_on_untracked_schema(tmp_path, monkeypatch):
    path = tmp_path / "unknown.sqlite3"
    monkeypatch.setenv("RESEARCH_DB_PATH", str(path))
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE foreign_schema (id INTEGER)")
    with pytest.raises(UntrackedSchemaError):
        initialize_store()
    with sqlite3.connect(path) as conn:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert tables == {"foreign_schema"}


def test_research_migration_checksum_is_enforced(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_DB_PATH", str(tmp_path / "checksum.sqlite3"))
    initialize_store((_INITIAL,))
    changed = Migration(
        1,
        "research-initial",
        ("CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT, extra TEXT)",),
    )
    with pytest.raises(ModuleDatabaseError, match="checksum mismatch"):
        initialize_store((changed,))


def test_research_default_path_is_module_scoped(monkeypatch):
    monkeypatch.delenv("RESEARCH_DB_PATH", raising=False)
    assert database_path().name == "research.sqlite3"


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
def test_research_database_rejects_migration_ledger_drift(
    tmp_path, monkeypatch, tamper_sql
):
    path = tmp_path / "ledger-drift.sqlite3"
    monkeypatch.setenv("RESEARCH_DB_PATH", str(path))
    initialize_store((_INITIAL,))
    with sqlite3.connect(path) as conn:
        conn.execute(tamper_sql)

    with pytest.raises(ModuleDatabaseError, match="history schema is incompatible"):
        initialize_store((_INITIAL,))


def test_research_database_rejects_owned_schema_drift(tmp_path, monkeypatch):
    path = tmp_path / "schema-drift.sqlite3"
    monkeypatch.setenv("RESEARCH_DB_PATH", str(path))
    initialize_store((_INITIAL,))
    with sqlite3.connect(path) as conn:
        conn.execute("ALTER TABLE module_probe ADD COLUMN unexpected TEXT")

    with pytest.raises(ModuleDatabaseError, match="schema does not match"):
        initialize_store((_INITIAL,))


def test_research_failed_migration_rolls_back_schema_and_history(tmp_path, monkeypatch):
    path = tmp_path / "rollback.sqlite3"
    monkeypatch.setenv("RESEARCH_DB_PATH", str(path))
    broken = Migration(
        1,
        "research-broken",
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

    initialize_store((_INITIAL,))
    with connection() as conn:
        assert conn.execute(
            "SELECT version FROM module_schema_migrations"
        ).fetchone()["version"] == 1
        assert conn.execute(
            "SELECT COUNT(*) FROM module_probe"
        ).fetchone()[0] == 0


def test_research_database_rejects_incomplete_migration_history(tmp_path, monkeypatch):
    path = tmp_path / "history-gap.sqlite3"
    monkeypatch.setenv("RESEARCH_DB_PATH", str(path))
    initialize_store((_INITIAL,))
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE module_schema_migrations SET version=2 WHERE version=1")

    with pytest.raises(ModuleDatabaseError, match="incomplete or unordered"):
        initialize_store((_INITIAL,))
