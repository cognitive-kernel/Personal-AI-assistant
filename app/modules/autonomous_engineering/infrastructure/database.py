"""Private SQLite database infrastructure for the autonomous-engineering module.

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

_MODULE_NAME = "autonomous-engineering"
_DB_ENV = "AUTONOMOUS_ENGINEERING_DB_PATH"
_DB_FILENAME = "autonomous_engineering.sqlite3"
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
            raise UntrackedSchemaError(
                f"{_MODULE_NAME} database has tables without trusted migration history; no changes were made."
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
        applied = {
            int(row["version"]): (str(row["migration_name"]), str(row["checksum"]))
            for row in conn.execute(
                f"SELECT version, migration_name, checksum FROM {_MIGRATION_TABLE}"
            )
        }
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
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()
