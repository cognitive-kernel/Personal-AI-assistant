import sqlite3
import pytest
from programming.database import Migration, ModuleDatabaseError, UntrackedSchemaError, connection, database_path, initialize_store

def test_programming_database_is_private_and_versioned(tmp_path, monkeypatch):
    path=tmp_path/"programming.sqlite3"
    monkeypatch.setenv("PROGRAMMING_DB_PATH",str(path))
    initialize_store((Migration(1,"programming-initial",("CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",)),))
    with connection() as conn:
        conn.execute("INSERT INTO module_probe(value) VALUES ('owned')")
        assert conn.execute("SELECT value FROM module_probe").fetchone()["value"]=="owned"
        assert conn.execute("SELECT version FROM module_schema_migrations").fetchone()["version"]==1
    assert path.is_file()

def test_programming_database_fails_closed_on_untracked_schema(tmp_path,monkeypatch):
    path=tmp_path/"unknown.sqlite3"; monkeypatch.setenv("PROGRAMMING_DB_PATH",str(path))
    conn=sqlite3.connect(path); conn.execute("CREATE TABLE foreign_schema (id INTEGER)"); conn.commit(); conn.close()
    with pytest.raises(UntrackedSchemaError): initialize_store()
    conn=sqlite3.connect(path)
    tables={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert tables=={"foreign_schema"}

def test_programming_migration_checksum_is_enforced(tmp_path,monkeypatch):
    monkeypatch.setenv("PROGRAMMING_DB_PATH",str(tmp_path/"checksum.sqlite3"))
    initialize_store((Migration(1,"programming-initial",("CREATE TABLE sample (id INTEGER)",)),))
    with pytest.raises(ModuleDatabaseError,match="checksum mismatch"):
        initialize_store((Migration(1,"programming-initial",("CREATE TABLE sample (id INTEGER, value TEXT)",)),))

def test_programming_default_path_is_module_scoped(monkeypatch):
    monkeypatch.delenv("PROGRAMMING_DB_PATH",raising=False)
    assert database_path().name=="programming.sqlite3"


def test_programming_repository_uses_private_redacted_run_history(tmp_path, monkeypatch):
    import hashlib
    from programming.repository import record_run, list_runs
    from programming.schema import MIGRATIONS

    path = tmp_path / "programming-domain.sqlite3"
    monkeypatch.setenv("PROGRAMMING_DB_PATH", str(path))
    initialize_store(MIGRATIONS)
    instruction = "sensitive instruction"
    source = "private source context"
    run_id = record_run({
        "instruction_sha256": hashlib.sha256(instruction.encode()).hexdigest(),
        "context_sha256": hashlib.sha256(source.encode()).hexdigest(),
    })
    rows = list_runs()
    assert rows[0]["id"] == run_id
    assert rows[0]["run_status"] == "completed"
    assert instruction not in str(rows)
    assert source not in str(rows)
    with connection() as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute(
            "SELECT COUNT(*) FROM module_schema_migrations"
        ).fetchone()[0] == 1


def test_failed_migration_rolls_back_without_losing_existing_run_history(tmp_path, monkeypatch):
    from programming.repository import record_run, list_runs
    from programming.schema import MIGRATIONS

    path = tmp_path / "rollback.sqlite3"
    monkeypatch.setenv("PROGRAMMING_DB_PATH", str(path))
    initialize_store(MIGRATIONS)
    run_id = record_run({
        "instruction_sha256": "a" * 64,
        "context_sha256": "b" * 64,
    })

    broken = Migration(2, "broken-upgrade", (
        "CREATE TABLE transient_upgrade_probe (id INTEGER PRIMARY KEY)",
        "INSERT INTO table_that_does_not_exist(value) VALUES ('failure')",
    ))
    with pytest.raises(sqlite3.OperationalError):
        initialize_store((*MIGRATIONS, broken))

    assert [row["id"] for row in list_runs()] == [run_id]
    with connection() as conn:
        assert conn.execute(
            "SELECT version FROM module_schema_migrations ORDER BY version"
        ).fetchall()[0]["version"] == 1
        assert conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='transient_upgrade_probe'"
        ).fetchone() is None
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []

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
def test_programming_rejects_migration_ledger_schema_drift(
    tmp_path, monkeypatch, tamper_sql
):
    from programming.schema import MIGRATIONS

    path = tmp_path / "ledger-drift.sqlite3"
    monkeypatch.setenv("PROGRAMMING_DB_PATH", str(path))
    initialize_store(MIGRATIONS)
    with sqlite3.connect(path) as conn:
        conn.execute(tamper_sql)

    with pytest.raises(
        ModuleDatabaseError, match="migration history schema is incompatible"
    ):
        initialize_store(MIGRATIONS)
