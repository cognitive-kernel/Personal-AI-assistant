"""Read-only import of Chat audit rows before the legacy Learning cutover."""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from pathlib import Path

from . import database
from .database import ChatAuditDatabaseError, import_research_audit_export
from ..api.learning_legacy_schema import CHAT_AUDIT_RETIREMENT_VERSION

_COLUMNS = (
    "id",
    "query_sha256",
    "answer_sha256",
    "route",
    "source_count",
    "sources_json",
    "review_status",
    "review_summary_json",
    "memory_refs_json",
    "duration_ms",
    "created_at",
)


def migrate_legacy_learning_audit(source_path: str | Path) -> int:
    """Copy the Chat-owned audit table from a legacy Learning DB into Chat's private store.

    The source is opened read-only and never modified. The import is idempotent,
    preserves row IDs and SQLite sequence state, and fails closed on unknown
    schema shapes or a table that survived its registered retirement migration.
    """
    candidate = Path(source_path).expanduser()
    if candidate.is_symlink():
        raise ChatAuditDatabaseError("Legacy Learning database must not be a symbolic link.")
    if not candidate.is_file():
        return 0
    source_path = candidate.resolve(strict=True)
    target_path = database.database_path().expanduser().resolve()
    if source_path == target_path:
        raise ChatAuditDatabaseError("Legacy Learning source and Chat audit target must be different files.")

    source_uri = source_path.as_uri() + "?mode=ro"
    with sqlite3.connect(source_uri, uri=True, timeout=10) as source:
        source.row_factory = sqlite3.Row
        tables = {
            str(row[0])
            for row in source.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        if "chat_research_runs" not in tables:
            return 0

        if "schema_migrations" in tables:
            version_row = source.execute(
                "SELECT MAX(version) FROM schema_migrations"
            ).fetchone()
            current_version = int(version_row[0] or 0) if version_row else 0
            if current_version >= CHAT_AUDIT_RETIREMENT_VERSION:
                raise ChatAuditDatabaseError(
                    "Legacy Chat audit table exists after its registered retirement version."
                )

        available = {
            str(row["name"])
            for row in source.execute("PRAGMA table_info(chat_research_runs)")
        }
        if available != set(_COLUMNS):
            raise ChatAuditDatabaseError(
                "Legacy Chat audit table does not match the reviewed module-owned schema."
            )

        records = [
            dict(row)
            for row in source.execute(
                "SELECT " + ",".join(f'"{column}"' for column in _COLUMNS)
                + ' FROM "chat_research_runs" ORDER BY rowid'
            )
        ]
        if len(records) > 50000:
            raise ChatAuditDatabaseError("Legacy Chat audit row count exceeds the import contract.")

        sequence = 0
        if "sqlite_sequence" in tables:
            sequence_row = source.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='chat_research_runs'"
            ).fetchone()
            sequence = int(sequence_row[0]) if sequence_row else 0

    payload = {
        "format": "chat-research-audit-export",
        "version": 1,
        "records": records,
        "sequence": sequence,
    }
    target_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".chat-legacy-audit-",
        suffix=".json",
        dir=target_path.parent,
    )
    os.close(descriptor)
    temporary_path = Path(temporary_name)
    try:
        temporary_path.write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
            encoding="utf-8",
        )
        imported = import_research_audit_export(str(temporary_path))
    finally:
        temporary_path.unlink(missing_ok=True)

    if imported != len(records):
        raise ChatAuditDatabaseError(
            "Legacy Chat audit transfer failed row-count verification."
        )
    return imported
