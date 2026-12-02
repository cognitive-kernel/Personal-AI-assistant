"""Storage module-owned SQLite catalog and checksummed migration lifecycle."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Iterator

_ENV = "STORAGE_DB_PATH"
_MIGRATIONS = "storage_module_migrations"


class StorageDatabaseError(RuntimeError):
    """Base error for Storage database lifecycle failures."""


class UntrackedStorageSchemaError(StorageDatabaseError):
    """Raised when an existing database has no trusted migration history."""


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    statements: tuple[str, ...]

    @property
    def checksum(self) -> str:
        # Keep the original payload shape stable for already-created module DBs.
        raw = json.dumps(
            [self.version, self.name, self.statements],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def database_path() -> Path:
    value = os.getenv(_ENV)
    return (
        Path(value).expanduser().resolve()
        if value
        else (Path.home() / ".storage-module" / "storage.sqlite3").resolve()
    )


def connect() -> sqlite3.Connection:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=15000")
    return conn


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def _schema_rows(conn: sqlite3.Connection) -> tuple[tuple[str, str, str, str], ...]:
    rows = conn.execute(
        """SELECT type,name,tbl_name,COALESCE(sql,'')
           FROM sqlite_master
           WHERE name NOT LIKE 'sqlite_%'
             AND name != ?
             AND tbl_name != ?
           ORDER BY type,name,tbl_name""",
        (_MIGRATIONS, _MIGRATIONS),
    ).fetchall()
    return tuple((str(row[0]), str(row[1]), str(row[2]), str(row[3])) for row in rows)


def _expected_schema_rows(migrations: tuple[Migration, ...]) -> tuple[tuple[str, str, str, str], ...]:
    memory = sqlite3.connect(":memory:")
    memory.execute("PRAGMA foreign_keys=ON")
    try:
        for migration in migrations:
            for statement in migration.statements:
                memory.execute(statement)
        return _schema_rows(memory)
    finally:
        memory.close()


def _backup_before_upgrade(conn: sqlite3.Connection) -> Path:
    source = database_path()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = source.with_name(f"{source.name}.pre-migration-{stamp}.bak")
    source_connection = sqlite3.connect(str(source), timeout=15)
    target = sqlite3.connect(str(backup), timeout=15)
    try:
        source_connection.backup(target)
        if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise StorageDatabaseError("Storage pre-migration backup failed integrity verification.")
        target.commit()
    except BaseException:
        target.close()
        backup.unlink(missing_ok=True)
        raise
    finally:
        source_connection.close()
    target.close()
    return backup


def _validate_database(conn: sqlite3.Connection, migrations: tuple[Migration, ...]) -> None:
    if migrations and _schema_rows(conn) != _expected_schema_rows(migrations):
        raise StorageDatabaseError("Storage schema does not match its checksummed migration contract.")
    if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise StorageDatabaseError("Storage database integrity check failed.")
    if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise StorageDatabaseError("Storage database contains foreign-key violations.")


def initialize_store(migrations: Iterable[Migration] = ()) -> None:
    ordered = tuple(migrations)
    versions = [migration.version for migration in ordered]
    if versions != sorted(set(versions)) or (
        versions and versions != list(range(1, len(versions) + 1))
    ):
        raise ValueError("Storage migrations must be unique, ascending, contiguous and start at 1.")

    conn = connect()
    try:
        history_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (_MIGRATIONS,),
        ).fetchone() is not None
        existing_objects = conn.execute(
            """SELECT 1 FROM sqlite_master
               WHERE type IN ('table','index','view','trigger')
                 AND name NOT LIKE 'sqlite_%' AND name != ?
               LIMIT 1""",
            (_MIGRATIONS,),
        ).fetchone()
        if not history_exists and existing_objects:
            raise UntrackedStorageSchemaError(
                "Storage database has untracked schema objects; no changes were made."
            )

        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            f"""CREATE TABLE IF NOT EXISTS {_MIGRATIONS}(
                version INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                checksum TEXT NOT NULL,
                applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        history = conn.execute(
            f"SELECT version,name,checksum FROM {_MIGRATIONS} ORDER BY version"
        ).fetchall()
        applied_versions = [int(row["version"]) for row in history]
        if applied_versions != list(range(1, len(applied_versions) + 1)):
            raise StorageDatabaseError("Storage migration history is incomplete or unordered.")

        registry = {migration.version: migration for migration in ordered}
        for row in history:
            migration = registry.get(int(row["version"]))
            if migration is None:
                raise StorageDatabaseError("Storage database schema is newer than this package.")
            if (row["name"], row["checksum"]) != (migration.name, migration.checksum):
                raise StorageDatabaseError(
                    f"Migration {migration.version} checksum mismatch."
                )

        current = applied_versions[-1] if applied_versions else 0
        pending = [migration for migration in ordered if migration.version > current]
        if pending and existing_objects:
            _backup_before_upgrade(conn)
        for migration in pending:
            if migration.version != current + 1:
                raise StorageDatabaseError(
                    f"Expected Storage migration {current + 1}, found {migration.version}."
                )
            for statement in migration.statements:
                conn.execute(statement)
            conn.execute(
                f"INSERT INTO {_MIGRATIONS}(version,name,checksum) VALUES(?,?,?)",
                (migration.version, migration.name, migration.checksum),
            )
            current = migration.version

        _validate_database(conn, ordered)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()
