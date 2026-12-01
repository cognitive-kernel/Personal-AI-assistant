"""Idempotent, non-destructive import from the former Learning task tables."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from urllib.parse import quote
from typing import Any

from .database import connection, database_path
from .migrations import initialize_store

_TASK_COLUMNS = (
    "id", "task_type", "payload_json", "priority", "status", "attempts",
    "max_attempts", "checkpoint_json", "result_json", "error", "scheduled_at",
    "lease_owner", "lease_expires_at", "lease_epoch", "dedupe_key",
    "created_at", "updated_at",
)
_CREATE_EVENT_INSERT_TRIGGER = """CREATE TRIGGER task_runtime_events_after_insert
   AFTER INSERT ON task_queue
   BEGIN
     INSERT INTO task_events(
       task_id, event_type, old_status, new_status,
       old_priority, new_priority, old_scheduled_at, new_scheduled_at
     ) VALUES (
       NEW.id, 'created', NULL, NEW.status,
       NULL, NEW.priority, NULL, NEW.scheduled_at
     );
   END"""
_CREATE_EVENT_UPDATE_TRIGGER = """CREATE TRIGGER task_runtime_events_after_update
   AFTER UPDATE ON task_queue
   WHEN OLD.status IS NOT NEW.status
     OR OLD.priority IS NOT NEW.priority
     OR OLD.scheduled_at IS NOT NEW.scheduled_at
   BEGIN
     INSERT INTO task_events(
       task_id, event_type, old_status, new_status,
       old_priority, new_priority, old_scheduled_at, new_scheduled_at
     ) VALUES (
       NEW.id,
       CASE
         WHEN OLD.status IS NOT NEW.status THEN 'status_changed'
         WHEN OLD.priority IS NOT NEW.priority THEN 'priority_changed'
         ELSE 'scheduled'
       END,
       OLD.status, NEW.status, OLD.priority, NEW.priority,
       OLD.scheduled_at, NEW.scheduled_at
     );
   END"""
_EVENT_COLUMNS = (
    "id", "task_id", "event_type", "old_status", "new_status", "old_priority",
    "new_priority", "old_scheduled_at", "new_scheduled_at", "occurred_at",
)


class LegacyImportError(RuntimeError):
    """Raised when legacy task data cannot be imported without ambiguity."""


def _digest_update(digest, row: sqlite3.Row) -> None:
    encoded = json.dumps(
        [row[key] for key in row.keys()],
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    digest.update(len(encoded).to_bytes(8, "big"))
    digest.update(encoded)


def _require_columns(conn: sqlite3.Connection, table: str, expected: tuple[str, ...]) -> None:
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()
    if exists is None:
        raise LegacyImportError(f"Legacy database is missing required table: {table}")
    actual = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
    missing = set(expected) - actual
    if missing:
        raise LegacyImportError(
            f"Legacy table {table} is missing required columns: {', '.join(sorted(missing))}"
        )


def _import_table(
    source: sqlite3.Connection,
    target: sqlite3.Connection,
    table: str,
    columns: tuple[str, ...],
    *,
    batch_size: int,
) -> tuple[int, str]:
    _require_columns(source, table, columns)
    names = ", ".join(columns)
    placeholders = ", ".join("?" for _ in columns)
    insert_sql = f"INSERT OR IGNORE INTO {table} ({names}) VALUES ({placeholders})"
    select_sql = f"SELECT {names} FROM {table} WHERE id=?"
    source_rows = source.execute(f"SELECT {names} FROM {table} ORDER BY id")
    digest = hashlib.sha256()
    count = 0

    while True:
        batch = source_rows.fetchmany(batch_size)
        if not batch:
            break
        for row in batch:
            values = tuple(row[column] for column in columns)
            target.execute(insert_sql, values)
            persisted = target.execute(select_sql, (row["id"],)).fetchone()
            if persisted is None or tuple(persisted[column] for column in columns) != values:
                raise LegacyImportError(
                    f"Conflicting legacy {table} row id={row['id']}; target data was not overwritten."
                )
            _digest_update(digest, row)
            count += 1
    return count, digest.hexdigest()


def import_legacy_learning_database(
    source_path: str | Path, *, batch_size: int = 500
) -> dict[str, Any]:
    """Copy queue and event rows without ATTACH, deletion, or overwriting conflicts.

    Legacy writers must be quiesced by the application before calling this
    function. The source is opened read-only and held in one snapshot transaction.
    """
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or not 1 <= batch_size <= 5000:
        raise ValueError("batch_size must be between 1 and 5000.")
    source_file = Path(source_path).expanduser().resolve()
    if not source_file.is_file():
        raise FileNotFoundError(source_file)
    if source_file == database_path():
        raise ValueError("Legacy source and Task Runtime target databases must be different files.")

    initialize_store()
    source_uri = "file:" + quote(source_file.as_posix(), safe="/:") + "?mode=ro"
    source = sqlite3.connect(source_uri, uri=True, timeout=15)
    source.row_factory = sqlite3.Row
    try:
        source.execute("BEGIN")
        with connection() as target:
            target.execute("BEGIN IMMEDIATE")
            # Queue inserts must not synthesize events with different timestamps.
            target.execute("DROP TRIGGER IF EXISTS task_runtime_events_after_insert")
            target.execute("DROP TRIGGER IF EXISTS task_runtime_events_after_update")
            task_count, task_digest = _import_table(
                source, target, "task_queue", _TASK_COLUMNS, batch_size=batch_size
            )
            event_count, event_digest = _import_table(
                source, target, "task_events", _EVENT_COLUMNS, batch_size=batch_size
            )
            target.execute(_CREATE_EVENT_INSERT_TRIGGER)
            target.execute(_CREATE_EVENT_UPDATE_TRIGGER)
            target.commit()
        return {
            "source": str(source_file),
            "tasks_imported_or_verified": task_count,
            "task_events_imported_or_verified": event_count,
            "task_sha256": task_digest,
            "task_events_sha256": event_digest,
            "source_modified": False,
        }
    except BaseException:
        raise
    finally:
        source.rollback()
        source.close()
