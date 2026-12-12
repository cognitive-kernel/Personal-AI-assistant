import sqlite3
import pytest
from app.modules.task_runtime.database import Migration, ModuleDatabaseError, UntrackedSchemaError, connection, database_path, initialize_store

def test_task_runtime_database_is_private_and_versioned(tmp_path,monkeypatch):
    path=tmp_path/"task_runtime.sqlite3"; monkeypatch.setenv("TASK_RUNTIME_DB_PATH",str(path))
    initialize_store((Migration(1,"task_runtime-initial",("CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",)),))
    with connection() as conn:
        conn.execute("INSERT INTO module_probe(value) VALUES ('owned')")
        assert conn.execute("SELECT value FROM module_probe").fetchone()["value"]=="owned"
        assert conn.execute("SELECT version FROM module_schema_migrations").fetchone()["version"]==1
    assert path.is_file()

def test_task_runtime_database_fails_closed_on_untracked_schema(tmp_path,monkeypatch):
    path=tmp_path/"unknown.sqlite3"; monkeypatch.setenv("TASK_RUNTIME_DB_PATH",str(path))
    conn=sqlite3.connect(path); conn.execute("CREATE TABLE foreign_schema (id INTEGER)"); conn.commit(); conn.close()
    with pytest.raises(UntrackedSchemaError): initialize_store()
    conn=sqlite3.connect(path); tables={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}; conn.close()
    assert tables=={"foreign_schema"}

def test_task_runtime_migration_checksum_is_enforced(tmp_path,monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH",str(tmp_path/"checksum.sqlite3"))
    initialize_store((Migration(1,"task_runtime-initial",("CREATE TABLE sample (id INTEGER)",)),))
    with pytest.raises(ModuleDatabaseError,match="checksum mismatch"):
        initialize_store((Migration(1,"task_runtime-initial",("CREATE TABLE sample (id INTEGER,value TEXT)",)),))

def test_task_runtime_default_path_is_module_scoped(monkeypatch):
    monkeypatch.delenv("TASK_RUNTIME_DB_PATH",raising=False)
    assert database_path().name=="task_runtime.sqlite3"



def test_task_runtime_rejects_schema_drift(tmp_path, monkeypatch):
    path = tmp_path / "drift.sqlite3"
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(path))
    migrations = (Migration(1, "one", ("CREATE TABLE sample (id INTEGER)",)),)
    initialize_store(migrations)
    conn = sqlite3.connect(path)
    conn.execute("ALTER TABLE sample ADD COLUMN unexpected TEXT")
    conn.commit()
    conn.close()
    with pytest.raises(ModuleDatabaseError, match="schema does not match"):
        initialize_store(migrations)


def test_task_runtime_rejects_future_migration_history(tmp_path, monkeypatch):
    path = tmp_path / "future.sqlite3"
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(path))
    migrations = (Migration(1, "one", ("CREATE TABLE sample (id INTEGER)",)),)
    initialize_store(migrations)
    conn = sqlite3.connect(path)
    conn.execute("UPDATE module_schema_migrations SET version=2 WHERE version=1")
    conn.commit()
    conn.close()
    with pytest.raises(ModuleDatabaseError, match="incomplete or unordered"):
        initialize_store(migrations)



def test_task_runtime_database_backs_up_committed_rows_before_upgrade(tmp_path, monkeypatch):
    path = tmp_path / "task_runtime.sqlite3"
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(path))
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

    backups = list(tmp_path.glob("task_runtime.sqlite3.pre-migration-*.bak"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as backup:
        assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert backup.execute("SELECT value FROM preserved_rows").fetchone()[0] == "keep-me"
        assert "upgraded" not in {
            row[1] for row in backup.execute("PRAGMA table_info(preserved_rows)")
        }
