import sqlite3
import pytest
from app.modules.storage.database import Migration, StorageDatabaseError, UntrackedStorageSchemaError, connection, database_path, initialize_store

def test_storage_database_runs_owned_migrations(tmp_path,monkeypatch):
    path=tmp_path/"storage.sqlite3"; monkeypatch.setenv("STORAGE_DB_PATH",str(path))
    initialize_store((Migration(1,"storage-catalog",("CREATE TABLE catalog (id INTEGER PRIMARY KEY)",)),))
    with connection() as conn: assert conn.execute("SELECT version FROM storage_module_migrations").fetchone()["version"]==1
    assert path.is_file()

def test_storage_database_rejects_untracked_schema(tmp_path,monkeypatch):
    path=tmp_path/"untracked.sqlite3"; monkeypatch.setenv("STORAGE_DB_PATH",str(path))
    conn=sqlite3.connect(path); conn.execute("CREATE TABLE unknown (id INTEGER)"); conn.commit(); conn.close()
    with pytest.raises(UntrackedStorageSchemaError): initialize_store()

def test_storage_migration_checksum_is_verified(tmp_path,monkeypatch):
    monkeypatch.setenv("STORAGE_DB_PATH",str(tmp_path/"checksum.sqlite3"))
    initialize_store((Migration(1,"one",("CREATE TABLE a (id INTEGER)",)),))
    with pytest.raises(StorageDatabaseError,match="checksum mismatch"): initialize_store((Migration(1,"one",("CREATE TABLE a (id INTEGER,x TEXT)",)),))