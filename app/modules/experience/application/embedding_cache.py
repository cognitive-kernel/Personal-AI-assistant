"""Standalone, rebuildable vector cache owned by Experience."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from ..infrastructure import database, schema


_MAX_CACHE_ROWS = 5000
_MAX_VECTOR_DIMENSIONS = 8192


def _positive_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{field} must be a positive integer.")
    return value


def _model_name(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 200:
        raise ValueError("model must contain 1–200 characters.")
    return value.strip()


def get_cached_embeddings(
    item_versions: list[tuple[int, int]], model: str
) -> dict[tuple[int, int], list[float]]:
    """Read cached vectors for explicit experience IDs/versions and one model."""
    if not isinstance(item_versions, list):
        raise ValueError("item_versions must be a list.")
    model = _model_name(model)
    normalized: list[tuple[int, int]] = []
    for item in item_versions:
        if not isinstance(item, tuple) or len(item) != 2:
            raise ValueError("Each item_versions entry must be an (experience_id, version) tuple.")
        normalized.append((_positive_int(item[0], "experience_id"), _positive_int(item[1], "version")))
    if not normalized:
        return {}

    schema.initialize_store()
    cached: dict[tuple[int, int], list[float]] = {}
    with database.connection() as conn:
        for offset in range(0, len(normalized), 400):
            chunk = normalized[offset:offset + 400]
            placeholders = ",".join("(?, ?)" for _ in chunk)
            params: list[Any] = [model]
            for experience_id, version in chunk:
                params.extend((experience_id, version))
            rows = conn.execute(
                f"""SELECT experience_id, experience_version, dimensions, embedding_json
                    FROM experience_embedding_cache
                    WHERE model=? AND (experience_id, experience_version) IN ({placeholders})""",
                params,
            ).fetchall()
            for row in rows:
                try:
                    vector = json.loads(row["embedding_json"])
                except (TypeError, ValueError):
                    continue
                if (
                    isinstance(vector, list)
                    and 1 <= len(vector) <= _MAX_VECTOR_DIMENSIONS
                    and int(row["dimensions"]) == len(vector)
                    and all(
                        isinstance(value, (int, float))
                        and not isinstance(value, bool)
                        and math.isfinite(value)
                        for value in vector
                    )
                ):
                    cached[(int(row["experience_id"]), int(row["experience_version"]))] = [
                        float(value) for value in vector
                    ]
    return cached


def save_embeddings(
    items: list[dict[str, Any]],
    vectors: list[list[float]],
    model: str,
    *,
    max_rows: int = _MAX_CACHE_ROWS,
) -> None:
    """Replace vectors for the supplied current versions and prune oldest cache rows."""
    if not isinstance(items, list) or not isinstance(vectors, list) or len(items) != len(vectors):
        raise ValueError("Embedding cache item/vector counts must match.")
    model = _model_name(model)
    if isinstance(max_rows, bool) or not isinstance(max_rows, int) or not 1 <= max_rows <= _MAX_CACHE_ROWS:
        raise ValueError(f"max_rows must be an integer from 1 to {_MAX_CACHE_ROWS}.")

    normalized: list[tuple[int, int, list[float]]] = []
    for item, vector in zip(items, vectors):
        if not isinstance(item, dict):
            raise ValueError("Each embedding cache item must be an object.")
        experience_id = _positive_int(item.get("id"), "experience_id")
        version = _positive_int(item.get("version"), "version")
        if (
            not isinstance(vector, list)
            or not 1 <= len(vector) <= _MAX_VECTOR_DIMENSIONS
            or any(
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not math.isfinite(value)
                for value in vector
            )
        ):
            raise ValueError("Each embedding vector must contain finite numeric values.")
        normalized.append((experience_id, version, [float(value) for value in vector]))

    schema.initialize_store()
    with database.connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        for experience_id, version, vector in normalized:
            conn.execute(
                """DELETE FROM experience_embedding_cache
                   WHERE experience_id=? AND (experience_version<>? OR model<>?)""",
                (experience_id, version, model),
            )
            conn.execute(
                """INSERT OR REPLACE INTO experience_embedding_cache(
                       experience_id, experience_version, model, dimensions, embedding_json
                   ) VALUES (?, ?, ?, ?, ?)""",
                (
                    experience_id, version, model, len(vector),
                    json.dumps(vector, separators=(",", ":"), allow_nan=False),
                ),
            )
        conn.execute(
            """DELETE FROM experience_embedding_cache
               WHERE (experience_id, experience_version, model) IN (
                   SELECT experience_id, experience_version, model
                   FROM experience_embedding_cache
                   ORDER BY created_at DESC, experience_id DESC, experience_version DESC
                   LIMIT -1 OFFSET ?
               )""",
            (max_rows,),
        )


def cache_metrics() -> dict[str, int]:
    """Return persistent cache row and byte counts without exposing vector contents."""
    schema.initialize_store()
    with database.connection() as conn:
        row = conn.execute(
            """SELECT COUNT(*) AS rows, COALESCE(SUM(length(embedding_json)), 0) AS bytes
               FROM experience_embedding_cache"""
        ).fetchone()
    return {"rows": int(row["rows"]), "bytes": int(row["bytes"]), "row_limit": _MAX_CACHE_ROWS}


def import_legacy_embedding_export(export_path: str) -> int:
    """Import a versioned JSON exchange file; never open another module's database."""
    candidate = Path(export_path).expanduser()
    if candidate.is_symlink():
        raise ValueError("Experience embedding export must not be a symbolic link.")
    path = candidate.resolve(strict=True)
    if not path.is_file() or path.stat().st_size > 10 * 1024 * 1024:
        raise ValueError("Experience embedding export must be a regular file no larger than 10 MiB.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Experience embedding export is not valid UTF-8 JSON.") from exc
    if (
        not isinstance(payload, dict)
        or set(payload) != {"format", "version", "records"}
        or payload.get("format") != "experience-embedding-export"
        or payload.get("version") != 1
        or not isinstance(payload.get("records"), list)
        or len(payload["records"]) > _MAX_CACHE_ROWS
    ):
        raise ValueError("Experience embedding export contract is unsupported or invalid.")

    normalized: list[tuple[int, int, str, int, str, str]] = []
    required = {
        "experience_id", "experience_version", "model",
        "dimensions", "embedding_json", "created_at",
    }
    for record in payload["records"]:
        if not isinstance(record, dict) or set(record) != required:
            raise ValueError("Experience embedding export contains an invalid record shape.")
        experience_id = _positive_int(record["experience_id"], "experience_id")
        version = _positive_int(record["experience_version"], "experience_version")
        model = _model_name(record["model"])
        dimensions = _positive_int(record["dimensions"], "dimensions")
        if dimensions > _MAX_VECTOR_DIMENSIONS:
            raise ValueError("Experience embedding export dimensions exceed the supported limit.")
        embedding_json = record["embedding_json"]
        created_at = record["created_at"]
        if not isinstance(embedding_json, str) or len(embedding_json) > 1024 * 1024:
            raise ValueError("Experience embedding export vector payload is invalid.")
        if not isinstance(created_at, str) or not created_at.strip() or len(created_at) > 64:
            raise ValueError("Experience embedding export timestamp is invalid.")
        try:
            vector = json.loads(embedding_json)
        except (TypeError, ValueError) as exc:
            raise ValueError("Experience embedding export contains invalid vector JSON.") from exc
        if (
            not isinstance(vector, list)
            or len(vector) != dimensions
            or any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(float(value))
                for value in vector
            )
        ):
            raise ValueError("Experience embedding export vector dimensions or values are invalid.")
        normalized.append((
            experience_id, version, model, dimensions,
            json.dumps(vector, separators=(",", ":"), allow_nan=False),
            created_at,
        ))

    schema.initialize_store()
    with database.connection() as destination:
        destination.execute("BEGIN IMMEDIATE")
        for values in normalized:
            destination.execute(
                """INSERT INTO experience_embedding_cache(
                       experience_id,experience_version,model,dimensions,embedding_json,created_at
                   ) VALUES (?,?,?,?,?,?) ON CONFLICT(experience_id,experience_version,model) DO NOTHING""",
                values,
            )
            stored = destination.execute(
                """SELECT dimensions,embedding_json,created_at
                   FROM experience_embedding_cache
                   WHERE experience_id=? AND experience_version=? AND model=?""",
                values[:3],
            ).fetchone()
            if stored is None or tuple(stored) != values[3:]:
                raise RuntimeError("Experience embedding export conflicts with the module-owned cache.")
        if len(normalized) > _MAX_CACHE_ROWS:
            destination.execute(
                """DELETE FROM experience_embedding_cache
                   WHERE (experience_id,experience_version,model) IN (
                       SELECT experience_id,experience_version,model
                       FROM experience_embedding_cache
                       ORDER BY created_at DESC,experience_id DESC,experience_version DESC
                       LIMIT -1 OFFSET ?
                   )""",
                (_MAX_CACHE_ROWS,),
            )
        integrity = destination.execute("PRAGMA integrity_check").fetchone()
        if integrity is None or integrity[0] != "ok":
            raise RuntimeError("Experience embedding cache failed integrity validation.")
    return len(normalized)
