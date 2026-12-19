"""Private SQLite database infrastructure for the cloud-resources module.

This implementation is intentionally owned by this module. It must not import
or reuse another module's database adapter, connection, migration or repository.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
import os
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Iterator

_MODULE_NAME = "cloud-resources"
_DB_ENV = "CLOUD_RESOURCES_DB_PATH"
_DB_FILENAME = "cloud_resources.sqlite3"
_MIGRATION_TABLE = "module_schema_migrations"


class ModuleDatabaseError(RuntimeError):
    """Base error for this module's private database."""


class UntrackedSchemaError(ModuleDatabaseError):
    """Existing tables have no trusted migration history."""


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
        payload = json.dumps(
            {
                "version": self.version,
                "migration_id": self.name,
                "statements": [statement.strip() for statement in self.statements],
            },
            ensure_ascii=False, separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def database_path() -> Path:
    configured = os.getenv(_DB_ENV)
    if configured and configured.strip():
        return Path(configured).expanduser().resolve()
    return (Path(__file__).resolve().parents[1] / _DB_FILENAME).resolve()


def connect() -> sqlite3.Connection:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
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


def _schema_rows(connection: sqlite3.Connection) -> tuple[tuple[str, str, str, str], ...]:
    return tuple(
        (str(row[0]), str(row[1]), str(row[2]), str(row[3]))
        for row in connection.execute(
            """SELECT type,name,tbl_name,COALESCE(sql,'')
               FROM sqlite_master
               WHERE name NOT LIKE 'sqlite_%' AND name NOT IN ('schema_migrations','module_schema_migrations') AND tbl_name NOT IN ('schema_migrations','module_schema_migrations')
               ORDER BY type,name,tbl_name"""
        )
    )


def _normalize_sql(value: str) -> str:
    return " ".join(value.split()).casefold()


def _validate_history_table(connection: sqlite3.Connection) -> None:
    """Reject unexpected schema changes to the module migration ledger."""
    row = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
        (_MIGRATION_TABLE,),
    ).fetchone()
    expected_sql = """
        CREATE TABLE module_schema_migrations (
            version INTEGER PRIMARY KEY,
            migration_name TEXT NOT NULL,
            checksum TEXT NOT NULL,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """
    if (
        row is None
        or not row["sql"]
        or _normalize_sql(str(row["sql"])) != _normalize_sql(expected_sql)
    ):
        raise ModuleDatabaseError(
            "Cloud Resources migration history schema is incompatible; manual review is required."
        )

    unexpected_objects = connection.execute(
        """
        SELECT type, name FROM sqlite_master
        WHERE tbl_name=? AND type IN ('index', 'trigger') AND sql IS NOT NULL
        """,
        (_MIGRATION_TABLE,),
    ).fetchall()
    if unexpected_objects:
        raise ModuleDatabaseError(
            "Cloud Resources migration history schema is incompatible; manual review is required."
        )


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


def _legacy_schema_matches(
    connection: sqlite3.Connection, migrations: tuple[Migration, ...]
) -> bool:
    if not migrations or connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
    ).fetchone() is None:
        return False
    try:
        history = connection.execute(
            "SELECT version,migration_id,checksum FROM schema_migrations ORDER BY version"
        ).fetchall()
        if not history or len(history) > len(migrations):
            return False
        legacy_migrations = migrations[:len(history)]
        for row, migration in zip(history, legacy_migrations):
            if (
                int(row["version"]) != migration.version
                or str(row["migration_id"]) != migration.name
                or str(row["checksum"]) != migration.checksum
            ):
                return False
        if _schema_rows(connection) != _expected_schema_rows(legacy_migrations):
            return False
        if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            return False
        if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
            return False
        return True
    except (sqlite3.DatabaseError, KeyError, TypeError, ValueError):
        return False


def _backup_database(connection: sqlite3.Connection) -> Path:
    source = database_path()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = source.with_name(f"{source.name}.pre-migration-{stamp}.bak")
    backup.parent.mkdir(parents=True, exist_ok=True)
    target = sqlite3.connect(str(backup), timeout=15)
    try:
        connection.backup(target)
        integrity = target.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise ModuleDatabaseError("Cloud Resources database backup failed integrity verification.")
        target.commit()
    except BaseException:
        target.close()
        backup.unlink(missing_ok=True)
        raise
    else:
        target.close()
    return backup


def _backup_and_begin_write(connection: sqlite3.Connection) -> Path:
    """Back up a committed snapshot, then acquire the writer lock safely.

    SQLite's backup API can block indefinitely when invoked on a connection
    that already owns an active write transaction. Snapshot first, then lock;
    reject the upgrade if another connection committed between those steps.
    """
    data_version = int(connection.execute("PRAGMA data_version").fetchone()[0])
    backup = _backup_database(connection)
    connection.execute("BEGIN IMMEDIATE")
    if int(connection.execute("PRAGMA data_version").fetchone()[0]) != data_version:
        connection.rollback()
        backup.unlink(missing_ok=True)
        raise ModuleDatabaseError(
            "Cloud Resources database changed during its pre-migration backup; retry initialization."
        )
    return backup


def initialize_store(migrations: Iterable[Migration] = ()) -> None:
    """Apply only the caller module's ordered, checksummed migrations."""
    ordered = tuple(migrations)
    versions = [item.version for item in ordered]
    if versions != sorted(set(versions)):
        raise ValueError("Migrations must have unique, ascending versions.")
    if versions and versions != list(range(1, len(versions) + 1)):
        raise ValueError("Migration versions must be contiguous and start at 1.")

    conn = connect()
    try:
        history_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (_MIGRATION_TABLE,),
        ).fetchone() is not None
        user_tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name<>?",
            (_MIGRATION_TABLE,),
        ).fetchall()
        if not history_exists and user_tables:
            if not _legacy_schema_matches(conn, ordered):
                raise UntrackedSchemaError(
                    f"{_MODULE_NAME} database has tables without a matching trusted migration history; no changes were made."
                )
            legacy_rows = conn.execute(
                "SELECT version,migration_id,checksum FROM schema_migrations ORDER BY version"
            ).fetchall()
            _backup_and_begin_write(conn)
            conn.execute(
                f"""CREATE TABLE {_MIGRATION_TABLE} (
                    version INTEGER PRIMARY KEY,
                    migration_name TEXT NOT NULL,
                    checksum TEXT NOT NULL,
                    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )"""
            )
            _validate_history_table(conn)
            for row in legacy_rows:
                conn.execute(
                    f"INSERT INTO {_MIGRATION_TABLE}(version,migration_name,checksum) VALUES(?,?,?)",
                    (int(row["version"]), str(row["migration_id"]), str(row["checksum"])),
                )
            conn.commit()
            history_exists = True

        applied_before = {}
        if history_exists:
            applied_before = {
                int(row["version"]): (str(row["migration_name"]), str(row["checksum"]))
                for row in conn.execute(
                    f"SELECT version, migration_name, checksum FROM {_MIGRATION_TABLE}"
                )
            }
        pending_before = [
            migration for migration in ordered
            if migration.version not in applied_before
        ]

        if pending_before and user_tables:
            # Snapshot before taking the write lock: SQLite's backup API must
            # not run on this connection while its write transaction is open.
            _backup_and_begin_write(conn)
        else:
            conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            f"""CREATE TABLE IF NOT EXISTS {_MIGRATION_TABLE} (
                version INTEGER PRIMARY KEY,
                migration_name TEXT NOT NULL,
                checksum TEXT NOT NULL,
                applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        _validate_history_table(conn)
        applied = {
            int(row["version"]): (str(row["migration_name"]), str(row["checksum"]))
            for row in conn.execute(
                f"SELECT version, migration_name, checksum FROM {_MIGRATION_TABLE}"
            )
        }
        if applied != applied_before:
            raise ModuleDatabaseError("Migration history changed during initialization; retry safely.")
        for migration in ordered:
            expected = (migration.name, migration.checksum)
            existing = applied.get(migration.version)
            if existing is not None:
                if existing != expected:
                    raise ModuleDatabaseError(
                        f"Migration {migration.version} checksum mismatch; manual review required."
                    )
                continue
            if applied and migration.version <= max(applied):
                raise ModuleDatabaseError(
                    f"Migration history is incomplete at version {migration.version}."
                )
            for statement in migration.statements:
                conn.execute(statement)
            conn.execute(
                f"INSERT INTO {_MIGRATION_TABLE}(version, migration_name, checksum) VALUES (?, ?, ?)",
                (migration.version, migration.name, migration.checksum),
            )
            applied[migration.version] = expected
        if applied and ordered and max(applied) > ordered[-1].version:
            raise ModuleDatabaseError("Database schema is newer than this module package.")
        if ordered and _schema_rows(conn) != _expected_schema_rows(ordered):
            raise ModuleDatabaseError("Cloud Resources schema does not match its checksummed migration contract.")
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ModuleDatabaseError("Cloud Resources database integrity check failed.")
        if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ModuleDatabaseError("Cloud Resources database contains foreign-key violations.")
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()
