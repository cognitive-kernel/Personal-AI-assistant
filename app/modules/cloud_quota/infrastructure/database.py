"""Private SQLite database infrastructure for the cloud-quota module.

This implementation is intentionally owned by this module. It must not import
or reuse another module's database adapter, connection, migration or repository.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

_MODULE_NAME = "cloud-quota"
_DB_ENV = "CLOUD_QUOTA_DB_PATH"
_DB_FILENAME = "cloud_quota.sqlite3"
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
            {"version": self.version, "name": self.name, "statements": self.statements},
            ensure_ascii=False, separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def database_path() -> Path:
    configured = os.getenv(_DB_ENV)
    if configured and configured.strip():
        return Path(configured).expanduser().resolve()
    return (Path.home() / ("." + _MODULE_NAME) / _DB_FILENAME).resolve()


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


def _normalize_sql(value: str) -> str:
    return " ".join(value.split()).casefold()


def _validate_history_table(conn: sqlite3.Connection) -> None:
    """Reject migration-ledger drift before trusting recorded checksums."""
    row = conn.execute(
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
            "Cloud Quota migration history schema is incompatible; manual review is required."
        )

    unexpected_objects = conn.execute(
        """
        SELECT type, name FROM sqlite_master
        WHERE tbl_name=? AND type IN ('index', 'trigger') AND sql IS NOT NULL
        """,
        (_MIGRATION_TABLE,),
    ).fetchall()
    if unexpected_objects:
        raise ModuleDatabaseError(
            "Cloud Quota migration history schema is incompatible; manual review is required."
        )


def _schema_rows(conn: sqlite3.Connection) -> tuple[tuple[str, str, str, str], ...]:
    rows = conn.execute(
        """
        SELECT type, name, tbl_name, COALESCE(sql, '')
        FROM sqlite_master
        WHERE name NOT LIKE 'sqlite_%'
          AND name != ?
          AND tbl_name != ?
        ORDER BY type, name, tbl_name
        """,
        (_MIGRATION_TABLE, _MIGRATION_TABLE),
    ).fetchall()
    return tuple(tuple(str(value) for value in row) for row in rows)


def _expected_schema_rows(
    migrations: tuple[Migration, ...],
) -> tuple[tuple[str, str, str, str], ...]:
    memory = sqlite3.connect(":memory:")
    memory.execute("PRAGMA foreign_keys=ON")
    try:
        for migration in migrations:
            for statement in migration.statements:
                memory.execute(statement)
        return _schema_rows(memory)
    finally:
        memory.close()


def _validate_database(
    conn: sqlite3.Connection, migrations: tuple[Migration, ...]
) -> None:
    if migrations and _schema_rows(conn) != _expected_schema_rows(migrations):
        raise ModuleDatabaseError(
            "Cloud Quota database schema does not match its checksummed migration contract."
        )
    if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ModuleDatabaseError("Cloud Quota database integrity check failed.")
    if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ModuleDatabaseError("Cloud Quota database contains foreign-key violations.")


def initialize_store(migrations: Iterable[Migration] = ()) -> None:
    """Apply only the caller module's ordered, checksummed migrations."""
    ordered = tuple(migrations)
    versions = [migration.version for migration in ordered]
    if versions != sorted(set(versions)) or (
        versions and versions != list(range(1, len(versions) + 1))
    ):
        raise ValueError(
            "Cloud Quota migration versions must be unique, ascending, contiguous and start at 1."
        )

    conn = connect()
    try:
        history_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (_MIGRATION_TABLE,),
        ).fetchone() is not None
        existing_objects = conn.execute(
            """
            SELECT 1 FROM sqlite_master
            WHERE type IN ('table', 'index', 'view', 'trigger')
              AND name NOT LIKE 'sqlite_%' AND name != ?
            LIMIT 1
            """,
            (_MIGRATION_TABLE,),
        ).fetchone()
        if not history_exists and existing_objects:
            raise UntrackedSchemaError(
                "Cloud Quota database has schema objects without trusted migration history; no changes were made."
            )

        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {_MIGRATION_TABLE} (
                version INTEGER PRIMARY KEY,
                migration_name TEXT NOT NULL,
                checksum TEXT NOT NULL,
                applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        _validate_history_table(conn)

        history = conn.execute(
            f"""
            SELECT version, migration_name, checksum
            FROM {_MIGRATION_TABLE}
            ORDER BY version
            """
        ).fetchall()
        applied_versions = [int(row["version"]) for row in history]
        if applied_versions != list(range(1, len(applied_versions) + 1)):
            raise ModuleDatabaseError(
                "Cloud Quota migration history is incomplete or unordered."
            )

        registry = {migration.version: migration for migration in ordered}
        for row in history:
            migration = registry.get(int(row["version"]))
            if migration is None:
                raise ModuleDatabaseError(
                    "Cloud Quota database schema is newer than this module package."
                )
            if (str(row["migration_name"]), str(row["checksum"])) != (
                migration.name,
                migration.checksum,
            ):
                raise ModuleDatabaseError(
                    f"Migration {migration.version} checksum mismatch; manual review required."
                )

        current = applied_versions[-1] if applied_versions else 0
        for migration in ordered:
            if migration.version <= current:
                continue
            if migration.version != current + 1:
                raise ModuleDatabaseError(
                    f"Expected Cloud Quota migration {current + 1}, found {migration.version}."
                )
            for statement in migration.statements:
                conn.execute(statement)
            conn.execute(
                f"""
                INSERT INTO {_MIGRATION_TABLE}(version, migration_name, checksum)
                VALUES (?, ?, ?)
                """,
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
