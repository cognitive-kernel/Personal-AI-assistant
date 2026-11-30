"""Storage module-owned SQLite catalog for migration and snapshot metadata."""
from __future__ import annotations
import hashlib, json, os, sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator
_ENV = "STORAGE_DB_PATH"
_MIGRATIONS = "storage_module_migrations"
class StorageDatabaseError(RuntimeError): pass
class UntrackedStorageSchemaError(StorageDatabaseError): pass
@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    statements: tuple[str, ...]
    @property
    def checksum(self) -> str:
        raw=json.dumps([self.version,self.name,self.statements],ensure_ascii=False,separators=(",",":"))
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()
def database_path() -> Path:
    value=os.getenv(_ENV)
    return Path(value).expanduser().resolve() if value else (Path.home()/".storage-module"/"storage.sqlite3").resolve()
def connect() -> sqlite3.Connection:
    path=database_path(); path.parent.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(str(path),timeout=15); conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON"); conn.execute("PRAGMA busy_timeout=15000")
    return conn
@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    conn=connect()
    try: yield conn; conn.commit()
    except BaseException: conn.rollback(); raise
    finally: conn.close()
def initialize_store(migrations: Iterable[Migration]=()) -> None:
    ordered=tuple(migrations); versions=[m.version for m in ordered]
    if versions!=sorted(set(versions)) or (versions and versions!=list(range(1,len(versions)+1))):
        raise ValueError("Storage migrations must be unique, ascending, contiguous and start at 1.")
    conn=connect()
    try:
        has=conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(_MIGRATIONS,)).fetchone() is not None
        tables=conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name<>?",(_MIGRATIONS,)).fetchall()
        if not has and tables: raise UntrackedStorageSchemaError("Storage database has untracked tables; no changes were made.")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(f"""CREATE TABLE IF NOT EXISTS {_MIGRATIONS}(version INTEGER PRIMARY KEY,name TEXT NOT NULL,checksum TEXT NOT NULL,applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        applied={int(r["version"]):(r["name"],r["checksum"]) for r in conn.execute(f"SELECT version,name,checksum FROM {_MIGRATIONS}")}
        for m in ordered:
            expected=(m.name,m.checksum)
            if m.version in applied:
                if applied[m.version]!=expected: raise StorageDatabaseError(f"Migration {m.version} checksum mismatch.")
                continue
            if applied and m.version<=max(applied): raise StorageDatabaseError("Storage migration history is incomplete.")
            for statement in m.statements: conn.execute(statement)
            conn.execute(f"INSERT INTO {_MIGRATIONS}(version,name,checksum) VALUES(?,?,?)",(m.version,m.name,m.checksum))
            applied[m.version]=expected
        if applied and ordered and max(applied)>ordered[-1].version: raise StorageDatabaseError("Storage database schema is newer than this package.")
        conn.commit()
    except BaseException: conn.rollback(); raise
    finally: conn.close()