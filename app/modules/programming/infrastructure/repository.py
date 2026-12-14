"""Programming-owned redacted assistance run history."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Any, Iterator

from . import database
from .schema import initialize_store


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    initialize_store()
    with database.connection() as conn:
        yield conn


def record_run(result: dict[str, Any]) -> int:
    if not isinstance(result, dict):
        raise ValueError("Programming run metadata must be an object.")
    instruction_hash = result.get("instruction_sha256")
    context_hash = result.get("context_sha256")
    if any(
        not isinstance(value, str) or len(value) != 64
        or any(char not in "0123456789abcdef" for char in value)
        for value in (instruction_hash, context_hash)
    ):
        raise ValueError("Programming run hashes must be lowercase SHA-256 values.")
    with connection() as conn:
        cursor = conn.execute(
            """INSERT INTO programming_assistance_runs(
                   instruction_sha256, context_sha256, run_status
               ) VALUES (?, ?, 'completed')""",
            (instruction_hash, context_hash),
        )
        return int(cursor.lastrowid)


def list_runs(*, limit: int = 50) -> list[dict[str, Any]]:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500.")
    with connection() as conn:
        rows = conn.execute(
            """SELECT id, instruction_sha256, context_sha256, run_status, created_at
               FROM programming_assistance_runs ORDER BY id DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]
