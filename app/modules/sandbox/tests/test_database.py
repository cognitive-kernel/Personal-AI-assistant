import sqlite3
from pathlib import Path
import sys

import pytest

_MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(_MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MODULE_ROOT))

from sandbox_runner.database import Migration, ModuleDatabaseError, UntrackedSchemaError, connection, database_path, initialize_store

def test_sandbox_database_is_private_and_versioned(tmp_path,monkeypatch):
    path=tmp_path/"sandbox.sqlite3"; monkeypatch.setenv("SANDBOX_DB_PATH",str(path))
    initialize_store((Migration(1,"sandbox-initial",("CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",)),))
    with connection() as conn:
        conn.execute("INSERT INTO module_probe(value) VALUES ('owned')")
        assert conn.execute("SELECT value FROM module_probe").fetchone()["value"]=="owned"
        assert conn.execute("SELECT version FROM module_schema_migrations").fetchone()["version"]==1
    assert path.is_file()

def test_sandbox_database_fails_closed_on_untracked_schema(tmp_path,monkeypatch):
    path=tmp_path/"unknown.sqlite3"; monkeypatch.setenv("SANDBOX_DB_PATH",str(path))
    conn=sqlite3.connect(path); conn.execute("CREATE TABLE foreign_schema (id INTEGER)"); conn.commit(); conn.close()
    with pytest.raises(UntrackedSchemaError): initialize_store()
    conn=sqlite3.connect(path); tables={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}; conn.close()
    assert tables=={"foreign_schema"}

def test_sandbox_migration_checksum_is_enforced(tmp_path,monkeypatch):
    monkeypatch.setenv("SANDBOX_DB_PATH",str(tmp_path/"checksum.sqlite3"))
    initialize_store((Migration(1,"sandbox-initial",("CREATE TABLE sample (id INTEGER)",)),))
    with pytest.raises(ModuleDatabaseError,match="checksum mismatch"):
        initialize_store((Migration(1,"sandbox-initial",("CREATE TABLE sample (id INTEGER,value TEXT)",)),))

def test_sandbox_default_path_is_module_scoped(monkeypatch):
    monkeypatch.delenv("SANDBOX_DB_PATH",raising=False)
    assert database_path().name=="sandbox.sqlite3"
