"""Read-only diagnostics for the application's module-owned SQLite stores."""
from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from ..config import defaults
from ..schema_migrations import schema_fingerprint
from .schema_registry import SETTINGS_MIGRATIONS, fingerprint_for_version
from ..modules.learning.api import get_storage_contract as learning_storage_contract
from ..modules.cloud_resources.api import get_storage_contract as cloud_resources_storage_contract
from ..modules.task_runtime.api import get_storage_contract as task_runtime_storage_contract


def _connect_read_only(path: Path) -> sqlite3.Connection:
    uri = path.resolve().as_uri() + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True, timeout=2)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    connection.execute("PRAGMA busy_timeout = 2000")
    return connection


def _inspect_settings_database(raw_path: str) -> dict[str, Any]:
    migrations = tuple(SETTINGS_MIGRATIONS)
    expected_version = migrations[-1].version if migrations else 0
    base: dict[str, Any] = {
        "name": "settings",
        "status": "unavailable",
        "schema_version": None,
        "expected_schema_version": expected_version,
        "integrity": "not_checked",
        "foreign_key_violations": None,
        "migration_history_valid": False,
        "schema_fingerprint_matches": False,
    }
    path = Path(raw_path)
    if not path.is_file():
        base["status"] = "missing"
        return base
    try:
        with closing(_connect_read_only(path)) as connection:
            integrity_rows = connection.execute("PRAGMA integrity_check").fetchall()
            integrity_ok = len(integrity_rows) == 1 and integrity_rows[0][0] == "ok"
            base["integrity"] = "ok" if integrity_ok else "failed"
            base["foreign_key_violations"] = len(connection.execute("PRAGMA foreign_key_check").fetchall())
            history_exists = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
            ).fetchone()
            if history_exists is None:
                base["status"] = "untracked_schema"
                return base
            rows = connection.execute(
                "SELECT version, migration_id, checksum FROM schema_migrations ORDER BY version"
            ).fetchall()
            known = {item.version: item for item in migrations}
            history_valid = bool(rows) and len(rows) <= len(migrations)
            history_valid = history_valid and [int(row["version"]) for row in rows] == list(range(1, len(rows) + 1))
            if history_valid:
                for row in rows:
                    migration = known.get(int(row["version"]))
                    if migration is None or row["migration_id"] != migration.migration_id or row["checksum"] != migration.checksum:
                        history_valid = False
                        break
            base["migration_history_valid"] = bool(history_valid)
            if rows:
                applied_version = int(rows[-1]["version"])
                base["schema_version"] = applied_version
            else:
                base["status"] = "untracked_schema"
                return base
            if history_valid:
                base["schema_fingerprint_matches"] = schema_fingerprint(connection) == fingerprint_for_version(migrations, applied_version)
            if not integrity_ok:
                base["status"] = "integrity_failed"
            elif base["foreign_key_violations"]:
                base["status"] = "foreign_key_violations"
            elif not history_valid:
                base["status"] = "invalid_migration_history"
            elif not base["schema_fingerprint_matches"]:
                base["status"] = "schema_drift"
            elif applied_version != expected_version:
                base["status"] = "outdated_schema"
            else:
                base["status"] = "ok"
            return base
    except (sqlite3.Error, OSError, ValueError):
        base["status"] = "unreadable"
        return base


def _module_fingerprint(migrations: tuple[Any, ...], version: int, history_table: str) -> str:
    with sqlite3.connect(":memory:") as connection:
        for migration in migrations:
            if migration.version > version:
                break
            for statement in migration.statements:
                connection.execute(statement)
        return schema_fingerprint(connection, history_table=history_table)


def _inspect_module_database(name: str, contract: dict[str, Any]) -> dict[str, Any]:
    path = Path(str(contract["database_path"]))
    migrations = tuple(contract["migrations"])
    history_table = str(contract.get("migration_table", "module_schema_migrations"))
    expected_version = migrations[-1].version if migrations else 0
    base: dict[str, Any] = {
        "name": name,
        "status": "unavailable",
        "schema_version": None,
        "expected_schema_version": expected_version,
        "integrity": "not_checked",
        "foreign_key_violations": None,
        "migration_history_valid": False,
        "schema_fingerprint_matches": False,
    }
    if not path.is_file():
        base["status"] = "missing"
        return base
    try:
        with closing(_connect_read_only(path)) as connection:
            integrity_rows = connection.execute("PRAGMA integrity_check").fetchall()
            integrity_ok = len(integrity_rows) == 1 and integrity_rows[0][0] == "ok"
            base["integrity"] = "ok" if integrity_ok else "failed"
            base["foreign_key_violations"] = len(connection.execute("PRAGMA foreign_key_check").fetchall())
            history_exists = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                (history_table,),
            ).fetchone()
            if history_exists is None:
                base["status"] = "untracked_schema"
                return base
            rows = connection.execute(
                f"SELECT version, migration_name, checksum FROM {history_table} ORDER BY version"
            ).fetchall()
            history_valid = (
                bool(rows)
                and len(rows) <= len(migrations)
                and [int(row["version"]) for row in rows] == list(range(1, len(rows) + 1))
            )
            known = {item.version: item for item in migrations}
            if history_valid:
                for row in rows:
                    migration = known.get(int(row["version"]))
                    if migration is None or row["migration_name"] != migration.name or row["checksum"] != migration.checksum:
                        history_valid = False
                        break
            base["migration_history_valid"] = bool(history_valid)
            if rows:
                applied_version = int(rows[-1]["version"])
                base["schema_version"] = applied_version
            else:
                base["status"] = "untracked_schema"
                return base
            if history_valid:
                expected = _module_fingerprint(migrations, applied_version, history_table)
                base["schema_fingerprint_matches"] = schema_fingerprint(connection, history_table=history_table) == expected
            if not integrity_ok:
                base["status"] = "integrity_failed"
            elif base["foreign_key_violations"]:
                base["status"] = "foreign_key_violations"
            elif not history_valid:
                base["status"] = "invalid_migration_history"
            elif not base["schema_fingerprint_matches"]:
                base["status"] = "schema_drift"
            elif applied_version != expected_version:
                base["status"] = "outdated_schema"
            else:
                base["status"] = "ok"
            return base
    except (sqlite3.Error, OSError, ValueError):
        base["status"] = "unreadable"
        return base


def check_storage_health() -> dict[str, Any]:
    """Inspect all configured stores without creating files or changing schema/data."""
    databases = [
        _inspect_settings_database(defaults.settings_db_path),
        _inspect_module_database("learning", learning_storage_contract()),
        _inspect_module_database("cloud_resources", cloud_resources_storage_contract()),
        _inspect_module_database("task_runtime", task_runtime_storage_contract()),
    ]
    all_healthy = all(database["status"] == "ok" for database in databases)
    return {
        "status": "ok" if all_healthy else "degraded",
        "read_only": True,
        "repair_performed": False,
        "databases": databases,
    }
