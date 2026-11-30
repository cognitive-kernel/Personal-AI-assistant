"""Standalone explicit feedback persistence owned by Experience."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from . import database
from .database import Migration

MIGRATIONS = (
    Migration(1, "experience-explicit-feedback", (
        """CREATE TABLE experience_feedback (
            experience_id INTEGER PRIMARY KEY CHECK(experience_id > 0),
            rating INTEGER NOT NULL CHECK(rating IN (-1, 1)),
            updated_at TEXT NOT NULL
        )""",
        "CREATE INDEX experience_feedback_rating ON experience_feedback(rating, updated_at DESC)",
    )),
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _validate_experience_id(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("experience_id must be a positive integer.")
    return value


def set_feedback(
    experience_id: int, rating: int, *,
    get_experience_status: Callable[[int], str],
) -> dict[str, Any]:
    experience_id = _validate_experience_id(experience_id)
    if isinstance(rating, bool) or not isinstance(rating, int) or rating not in (-1, 1):
        raise ValueError("Feedback rating must be -1 or 1 (integers only).")
    if get_experience_status(experience_id) != "verified":
        raise ValueError("Feedback can only be recorded for a verified experience.")
    updated_at = _now()
    database.initialize_store(MIGRATIONS)
    with database.connection() as conn:
        conn.execute(
            """INSERT INTO experience_feedback(experience_id, rating, updated_at)
               VALUES (?, ?, ?)
               ON CONFLICT(experience_id) DO UPDATE SET
                   rating=excluded.rating, updated_at=excluded.updated_at""",
            (experience_id, rating, updated_at),
        )
        row = conn.execute(
            "SELECT experience_id, rating, updated_at FROM experience_feedback WHERE experience_id=?",
            (experience_id,),
        ).fetchone()
    return dict(row)


def get_feedback_map(experience_ids: list[int] | None = None) -> dict[int, dict[str, Any]]:
    """Return explicit feedback for selected records, or all feedback when omitted."""
    database.initialize_store(MIGRATIONS)
    with database.connection() as conn:
        if experience_ids is None:
            rows = conn.execute(
                "SELECT experience_id, rating, updated_at FROM experience_feedback"
            ).fetchall()
        else:
            if not isinstance(experience_ids, list):
                raise ValueError("experience_ids must be a list of positive integers.")
            if any(isinstance(value, bool) or not isinstance(value, int) or value < 1 for value in experience_ids):
                raise ValueError("experience_ids must be a list of positive integers.")
            ids = sorted(set(experience_ids))
            if not ids:
                return {}
            placeholders = ",".join("?" for _ in ids)
            rows = conn.execute(
                f"SELECT experience_id, rating, updated_at FROM experience_feedback WHERE experience_id IN ({placeholders})",
                ids,
            ).fetchall()
    return {
        int(row["experience_id"]): {
            "rating": int(row["rating"]),
            "updated_at": str(row["updated_at"]),
        }
        for row in rows
    }


def delete_feedback(
    experience_id: int, *,
    get_experience_status: Callable[[int], str],
) -> bool:
    experience_id = _validate_experience_id(experience_id)
    get_experience_status(experience_id)  # Preserve the host's not-found contract.
    database.initialize_store(MIGRATIONS)
    with database.connection() as conn:
        cursor = conn.execute(
            "DELETE FROM experience_feedback WHERE experience_id=?",
            (experience_id,),
        )
    return cursor.rowcount > 0
