"""Private SQLite database infrastructure for the Learning module."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable, Iterator

_MODULE_NAME = "learning"
_DB_ENV = "LEARNING_MODULE_DB_PATH"
_DB_FILENAME = "learning.sqlite3"
_MIGRATION_TABLE = "module_schema_migrations"
_DATABASE_PATH_PROVIDER: Callable[[], str | Path] | None = None
_DATABASE_PATH_PROVIDER_LOCK = threading.RLock()


def configure_database_path(provider: Callable[[], str | Path] | None) -> None:
    """Allow a Host composition root to choose a separate module-owned file."""
    if provider is not None and not callable(provider):
        raise TypeError("Learning database path provider must be callable.")
    global _DATABASE_PATH_PROVIDER
    with _DATABASE_PATH_PROVIDER_LOCK:
        _DATABASE_PATH_PROVIDER = provider


class ModuleDatabaseError(RuntimeError):
    """Base error for this module's private database."""


class UntrackedSchemaError(ModuleDatabaseError):
    """Existing schema objects have no trusted migration history."""


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    statements: tuple[str, ...]

    def __post_init__(self) -> None:
        if isinstance(self.version, bool) or not isinstance(self.version, int) or self.version < 1:
            raise ValueError("Migration version must be a positive integer.")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Migration name must be non-empty.")
        if not isinstance(self.statements, tuple) or any(
            not isinstance(statement, str) or not statement.strip()
            for statement in self.statements
        ):
            raise ValueError("Migration statements must be a tuple of non-empty SQL strings.")

    @property
    def checksum(self) -> str:
        # Keep the existing payload shape stable for module databases already in use.
        payload = json.dumps(
            {"version": self.version, "name": self.name, "statements": self.statements},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def database_path() -> Path:
    configured = os.getenv(_DB_ENV)
    if configured and configured.strip():
        return Path(configured).expanduser().resolve()
    with _DATABASE_PATH_PROVIDER_LOCK:
        provider = _DATABASE_PATH_PROVIDER
    if provider is not None:
        supplied = provider()
        if not isinstance(supplied, (str, Path)):
            raise TypeError("Learning database path provider must return a path.")
        return Path(supplied).expanduser().resolve()
    return (Path.home() / ("." + _MODULE_NAME) / _DB_FILENAME).resolve()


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
        (_MIGRATION_TABLE, _MIGRATION_TABLE),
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
            raise ModuleDatabaseError("Learning pre-migration backup failed integrity verification.")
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
        raise ModuleDatabaseError("Learning schema does not match its checksummed migration contract.")
    if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ModuleDatabaseError("Learning database integrity check failed.")
    if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ModuleDatabaseError("Learning database contains foreign-key violations.")


def initialize_store(migrations: Iterable[Migration] = ()) -> None:
    ordered = tuple(migrations)
    versions = [migration.version for migration in ordered]
    if versions != sorted(set(versions)) or (
        versions and versions != list(range(1, len(versions) + 1))
    ):
        raise ValueError("Migration versions must be unique, ascending, contiguous and start at 1.")

    conn = connect()
    try:
        history_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (_MIGRATION_TABLE,),
        ).fetchone() is not None
        existing_objects = conn.execute(
            """SELECT 1 FROM sqlite_master
               WHERE type IN ('table','index','view','trigger')
                 AND name NOT LIKE 'sqlite_%' AND name != ?
               LIMIT 1""",
            (_MIGRATION_TABLE,),
        ).fetchone()
        if not history_exists and existing_objects:
            raise UntrackedSchemaError(
                f"{_MODULE_NAME} database has untracked schema objects; no changes were made."
            )

        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            f"""CREATE TABLE IF NOT EXISTS {_MIGRATION_TABLE} (
                version INTEGER PRIMARY KEY,
                migration_name TEXT NOT NULL,
                checksum TEXT NOT NULL,
                applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        history = conn.execute(
            f"SELECT version,migration_name,checksum FROM {_MIGRATION_TABLE} ORDER BY version"
        ).fetchall()
        applied_versions = [int(row["version"]) for row in history]
        if applied_versions != list(range(1, len(applied_versions) + 1)):
            raise ModuleDatabaseError("Migration history is incomplete or unordered.")

        registry = {migration.version: migration for migration in ordered}
        for row in history:
            migration = registry.get(int(row["version"]))
            if migration is None:
                raise ModuleDatabaseError("Database schema is newer than this module package.")
            if (row["migration_name"], row["checksum"]) != (migration.name, migration.checksum):
                raise ModuleDatabaseError(
                    f"Migration {migration.version} checksum mismatch; manual review required."
                )

        current = applied_versions[-1] if applied_versions else 0
        pending = [migration for migration in ordered if migration.version > current]
        if pending and existing_objects:
            _backup_before_upgrade(conn)
        for migration in pending:
            if migration.version != current + 1:
                raise ModuleDatabaseError(
                    f"Expected Learning migration version {current + 1}, found {migration.version}."
                )
            for statement in migration.statements:
                conn.execute(statement)
            conn.execute(
                f"INSERT INTO {_MIGRATION_TABLE}(version,migration_name,checksum) VALUES(?,?,?)",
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


_INITIALIZATION_LOCK = threading.RLock()
_INITIALIZED_PATHS: set[Path] = set()


def ensure_initialized() -> None:
    """Initialize and validate this module's private store once per database path."""
    path = database_path()
    with _INITIALIZATION_LOCK:
        if path in _INITIALIZED_PATHS and path.is_file():
            return
        from .migrations import LEARNING_MIGRATIONS

        initialize_store(LEARNING_MIGRATIONS)
        _INITIALIZED_PATHS.add(path)


def learning_connection():
    """Return a transaction context for the Learning-owned private database."""
    ensure_initialized()
    return connection()


__all__ = ["ModuleDatabaseError", "UntrackedSchemaError", "Migration", "configure_database_path", "database_path", "connect", "connection", "initialize_store", "ensure_initialized", "learning_connection"]
