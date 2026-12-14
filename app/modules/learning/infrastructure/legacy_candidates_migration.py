"""Idempotent, non-destructive adoption of legacy Chat candidate records."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from . import database
from .migrations import initialize_learning_store

_COLUMNS = (
    "id", "conversation_id", "message_id", "user_message_id", "task_id",
    "source_kind", "topic_hint", "content", "content_sha256", "provenance_json",
    "status", "created_at", "updated_at",
)


class LegacyCandidateMigrationError(RuntimeError):
    """Legacy candidate data could not be copied and verified safely."""


def _fingerprint(row: Any) -> str:
    payload = json.dumps([row[column] for column in _COLUMNS], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def migrate_legacy_chat_candidates(source_path: str | Path) -> dict[str, int | str]:
    """Copy the legacy candidate table into Learning's private DB without deleting the source."""
    source = Path(source_path).expanduser().resolve()
    target = database.database_path()
    if source == target:
        raise LegacyCandidateMigrationError("Legacy source and module destination must be different files.")
    if not source.is_file():
        return {"status": "source_missing", "copied": 0, "verified": 0}

    initialize_learning_store()
    uri = source.as_uri() + "?mode=ro"
    legacy = sqlite3.connect(uri, uri=True, timeout=10)
    legacy.row_factory = sqlite3.Row
    try:
        table = legacy.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='learning_chat_candidates'"
        ).fetchone()
        if table is None:
            return {"status": "table_missing", "copied": 0, "verified": 0}
        actual_columns = tuple(
            row["name"] for row in legacy.execute("PRAGMA table_info(learning_chat_candidates)")
        )
        if actual_columns != _COLUMNS:
            raise LegacyCandidateMigrationError("Legacy candidate table columns do not match the reviewed schema.")
        rows = legacy.execute(
            "SELECT " + ",".join(_COLUMNS) + " FROM learning_chat_candidates ORDER BY id"
        ).fetchall()
        source_fingerprints = {int(row["id"]): _fingerprint(row) for row in rows}
        copied = 0
        with database.connection() as destination:
            destination.execute("BEGIN IMMEDIATE")
            for row in rows:
                values = tuple(row[column] for column in _COLUMNS)
                existing = destination.execute(
                    "SELECT " + ",".join(_COLUMNS) + " FROM learning_chat_candidates WHERE id=?",
                    (row["id"],),
                ).fetchone()
                if existing is not None:
                    if _fingerprint(existing) != source_fingerprints[int(row["id"])]:
                        raise LegacyCandidateMigrationError(
                            f"Candidate ID {row['id']} exists with different content; migration stopped."
                        )
                    continue
                placeholders = ",".join("?" for _ in _COLUMNS)
                destination.execute(
                    "INSERT INTO learning_chat_candidates(" + ",".join(_COLUMNS) + ") VALUES (" + placeholders + ")",
                    values,
                )
                copied += 1
            verified_rows = destination.execute(
                "SELECT " + ",".join(_COLUMNS) + " FROM learning_chat_candidates WHERE id IN ("
                + (",".join("?" for _ in source_fingerprints) or "NULL") + ")",
                tuple(source_fingerprints),
            ).fetchall()
            verified = {int(row["id"]): _fingerprint(row) for row in verified_rows}
            if verified != source_fingerprints:
                raise LegacyCandidateMigrationError("Candidate row count or content verification failed.")
        return {"status": "verified", "copied": copied, "verified": len(source_fingerprints)}
    finally:
        legacy.close()
