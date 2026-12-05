"""Standalone explicit feedback persistence owned by Experience."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from ..infrastructure import database, schema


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
    schema.initialize_store()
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
    schema.initialize_store()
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
    schema.initialize_store()
    with database.connection() as conn:
        cursor = conn.execute(
            "DELETE FROM experience_feedback WHERE experience_id=?",
            (experience_id,),
        )
    return cursor.rowcount > 0


def import_feedback_export(export_path: str) -> int:
    """Import a versioned feedback exchange file without opening Learning's database."""
    import json
    from pathlib import Path

    candidate = Path(export_path).expanduser()
    if candidate.is_symlink():
        raise ValueError("Experience feedback export must not be a symbolic link.")
    path = candidate.resolve(strict=True)
    if not path.is_file() or path.stat().st_size > 10 * 1024 * 1024:
        raise ValueError("Experience feedback export must be a regular file no larger than 10 MiB.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Experience feedback export is not valid UTF-8 JSON.") from exc
    if (
        not isinstance(payload, dict)
        or set(payload) != {"format", "version", "records"}
        or payload.get("format") != "experience-feedback-export"
        or payload.get("version") != 1
        or not isinstance(payload.get("records"), list)
        or len(payload["records"]) > 50000
    ):
        raise ValueError("Experience feedback export contract is unsupported or invalid.")

    normalized: list[tuple[int, int, str]] = []
    for row in payload["records"]:
        if not isinstance(row, dict) or set(row) != {"experience_id", "rating", "updated_at"}:
            raise ValueError("Experience feedback export contains an invalid record shape.")
        experience_id = _validate_experience_id(row["experience_id"])
        rating = row["rating"]
        updated_at = row["updated_at"]
        if isinstance(rating, bool) or not isinstance(rating, int) or rating not in (-1, 1):
            raise ValueError("Experience feedback export contains an invalid rating.")
        if not isinstance(updated_at, str) or not updated_at.strip() or len(updated_at) > 64:
            raise ValueError("Experience feedback export contains an invalid timestamp.")
        normalized.append((experience_id, rating, updated_at))
    if len({row[0] for row in normalized}) != len(normalized):
        raise ValueError("Experience feedback export contains duplicate experience IDs.")

    schema.initialize_store()
    with database.connection() as destination:
        destination.execute("BEGIN IMMEDIATE")
        for values in normalized:
            destination.execute(
                """INSERT INTO experience_feedback(experience_id,rating,updated_at)
                   VALUES (?,?,?) ON CONFLICT(experience_id) DO NOTHING""",
                values,
            )
            stored = destination.execute(
                "SELECT experience_id,rating,updated_at FROM experience_feedback WHERE experience_id=?",
                (values[0],),
            ).fetchone()
            if stored is None or tuple(stored) != values:
                raise RuntimeError("Imported Experience feedback conflicts with module-owned data.")
    return len(normalized)
