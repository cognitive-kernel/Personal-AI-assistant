"""Standalone, best-effort numeric model-usage telemetry for LLM Runtime."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import logging
import os
import json
import sqlite3
import tempfile
from typing import Any, Iterator
from pathlib import Path

from ..infrastructure import database

logger = logging.getLogger("llm_runtime.usage_metrics")
_CURRENT_TASK_ID: ContextVar[int | None] = ContextVar("llm_runtime_usage_task_id", default=None)
_PURPOSES = {"chat", "learning", "programming", "factual_review", "research_plan"}
_MAX_SQLITE_INT = (1 << 63) - 1

_MIGRATIONS = (
    database.Migration(1, "model-usage-telemetry", (
        """CREATE TABLE model_usage_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL CHECK(task_id > 0),
            purpose TEXT NOT NULL CHECK(purpose IN ('chat','learning','programming','factual_review','research_plan')),
            model_name TEXT NOT NULL CHECK(length(trim(model_name)) BETWEEN 1 AND 200),
            prompt_tokens INTEGER NOT NULL DEFAULT 0 CHECK(prompt_tokens >= 0),
            completion_tokens INTEGER NOT NULL DEFAULT 0 CHECK(completion_tokens >= 0),
            total_duration_ns INTEGER NOT NULL DEFAULT 0 CHECK(total_duration_ns >= 0),
            load_duration_ns INTEGER NOT NULL DEFAULT 0 CHECK(load_duration_ns >= 0),
            prompt_eval_duration_ns INTEGER NOT NULL DEFAULT 0 CHECK(prompt_eval_duration_ns >= 0),
            eval_duration_ns INTEGER NOT NULL DEFAULT 0 CHECK(eval_duration_ns >= 0),
            estimated_cost_microusd INTEGER CHECK(estimated_cost_microusd IS NULL OR estimated_cost_microusd >= 0),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX idx_model_usage_task ON model_usage_events(task_id, id)",
        "CREATE INDEX idx_model_usage_purpose_created ON model_usage_events(purpose, created_at DESC)",
        "CREATE INDEX idx_model_usage_cost ON model_usage_events(estimated_cost_microusd, created_at DESC)",
    )),
)


def initialize_store() -> None:
    database.initialize_store(_MIGRATIONS)


@contextmanager
def capture_task(task_id: int) -> Iterator[None]:
    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
        raise ValueError("task_id must be a positive integer.")
    token = _CURRENT_TASK_ID.set(task_id)
    try:
        yield
    finally:
        _CURRENT_TASK_ID.reset(token)


def current_task_id() -> int | None:
    return _CURRENT_TASK_ID.get()


def _metric(response: dict[str, Any], key: str) -> int:
    value = response.get(key, 0)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return 0
    return min(value, _MAX_SQLITE_INT)


def token_counts(response: dict[str, Any]) -> tuple[int, int]:
    """Return bounded prompt/completion token counts from a provider response."""
    if not isinstance(response, dict):
        return 0, 0
    return _metric(response, "prompt_eval_count"), _metric(response, "eval_count")


def record_ollama_response(
    *, purpose: str, model: str, response: dict[str, Any],
    task_id: int | None = None, estimated_cost_microusd: int | None = None,
) -> bool:
    """Persist bounded numeric telemetry; task_id is an external correlation ID, not an FK."""
    active_task_id = current_task_id() if task_id is None else task_id
    if isinstance(active_task_id, bool) or not isinstance(active_task_id, int) or active_task_id < 1:
        return False
    if purpose not in _PURPOSES or not isinstance(model, str) or not model.strip() or len(model) > 200:
        return False
    if not isinstance(response, dict):
        return False
    if estimated_cost_microusd is not None and (
        isinstance(estimated_cost_microusd, bool)
        or not isinstance(estimated_cost_microusd, int)
        or estimated_cost_microusd < 0
    ):
        estimated_cost_microusd = None
    values = {
        "prompt_tokens": _metric(response, "prompt_eval_count"),
        "completion_tokens": _metric(response, "eval_count"),
        "total_duration_ns": _metric(response, "total_duration"),
        "load_duration_ns": _metric(response, "load_duration"),
        "prompt_eval_duration_ns": _metric(response, "prompt_eval_duration"),
        "eval_duration_ns": _metric(response, "eval_duration"),
    }
    if not any(values.values()):
        return False
    try:
        initialize_store()
        with database.connection() as connection:
            connection.execute(
                """INSERT INTO model_usage_events(
                    task_id,purpose,model_name,prompt_tokens,completion_tokens,
                    total_duration_ns,load_duration_ns,prompt_eval_duration_ns,
                    eval_duration_ns,estimated_cost_microusd
                ) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    active_task_id,purpose,model.strip(),values["prompt_tokens"],
                    values["completion_tokens"],values["total_duration_ns"],
                    values["load_duration_ns"],values["prompt_eval_duration_ns"],
                    values["eval_duration_ns"],estimated_cost_microusd,
                ),
            )
        if os.environ.get("LLM_USAGE_EXPORT_PATH", "").strip():
            try:
                export_usage_events()
            except Exception as export_exc:
                logger.warning("Model usage exchange export could not be published (%s).", type(export_exc).__name__)
        return True
    except Exception as exc:
        logger.warning("Model usage telemetry could not be stored (%s).", type(exc).__name__)
        return False


def export_usage_events(export_path: str | None = None, *, limit: int = 5000) -> int:
    """Atomically publish a bounded schema-versioned exchange file for optional consumers."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100000:
        raise ValueError("limit must be an integer from 1 to 100000.")
    supplied_path = export_path or os.environ.get("LLM_USAGE_EXPORT_PATH", "").strip()
    if not supplied_path:
        raise ValueError("LLM_USAGE_EXPORT_PATH must be configured before exporting usage telemetry.")
    candidate = Path(supplied_path).expanduser()
    if candidate.is_symlink():
        raise ValueError("LLM usage export target must not be a symbolic link.")
    parent = candidate.parent
    if parent.exists() and parent.is_symlink():
        raise ValueError("LLM usage export directory must not be a symbolic link.")
    parent.mkdir(parents=True, exist_ok=True)
    if parent.is_symlink() or not parent.is_dir():
        raise ValueError("LLM usage export directory must be a regular directory.")

    initialize_store()
    with database.connection() as connection:
        rows = connection.execute(
            """SELECT id,task_id,purpose,model_name,prompt_tokens,completion_tokens,
                      total_duration_ns,load_duration_ns,prompt_eval_duration_ns,
                      eval_duration_ns,estimated_cost_microusd,created_at
               FROM model_usage_events ORDER BY id DESC LIMIT ?""",
            (limit,),
        ).fetchall()
        sequence_row = connection.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='model_usage_events'"
        ).fetchone()
    records = [dict(row) for row in reversed(rows)]
    sequence = max(
        int(sequence_row["seq"]) if sequence_row is not None else 0,
        max((int(row["id"]) for row in records), default=0),
    )
    payload = {
        "format": "llm-usage-export",
        "version": 1,
        "records": records,
        "sequence": sequence,
    }
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(encoded) > 20 * 1024 * 1024:
        raise ValueError("LLM usage export exceeds the 20 MiB contract limit.")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".llm-usage-export-", suffix=".tmp", dir=str(parent)
    )
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, candidate)
        try:
            directory_fd = os.open(str(parent), getattr(os, "O_DIRECTORY", 0) | os.O_RDONLY)
        except (AttributeError, OSError):
            directory_fd = None
        if directory_fd is not None:
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
    finally:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
    return len(records)


def import_usage_export(export_path: str) -> int:
    """Import a versioned telemetry export without opening the Learning database."""
    import json

    candidate = Path(export_path).expanduser()
    if candidate.is_symlink():
        raise ValueError("LLM usage export must not be a symbolic link.")
    path = candidate.resolve(strict=True)
    if not path.is_file() or path.stat().st_size > 20 * 1024 * 1024:
        raise ValueError("LLM usage export must be a regular file no larger than 20 MiB.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("LLM usage export is not valid UTF-8 JSON.") from exc
    columns = (
        "id","task_id","purpose","model_name","prompt_tokens","completion_tokens",
        "total_duration_ns","load_duration_ns","prompt_eval_duration_ns",
        "eval_duration_ns","estimated_cost_microusd","created_at",
    )
    if (
        not isinstance(payload, dict)
        or set(payload) != {"format", "version", "records", "sequence"}
        or payload.get("format") != "llm-usage-export"
        or payload.get("version") != 1
        or not isinstance(payload.get("records"), list)
        or len(payload["records"]) > 100000
        or isinstance(payload.get("sequence"), bool)
        or not isinstance(payload.get("sequence"), int)
        or payload["sequence"] < 0
    ):
        raise ValueError("LLM usage export contract is unsupported or invalid.")

    normalized = []
    for row in payload["records"]:
        if not isinstance(row, dict) or set(row) != set(columns):
            raise ValueError("LLM usage export contains an invalid record shape.")
        if isinstance(row["id"], bool) or not isinstance(row["id"], int) or row["id"] < 1:
            raise ValueError("LLM usage export contains an invalid event ID.")
        if isinstance(row["task_id"], bool) or not isinstance(row["task_id"], int) or row["task_id"] < 1:
            raise ValueError("LLM usage export contains an invalid external task ID.")
        if row["purpose"] not in _PURPOSES:
            raise ValueError("LLM usage export contains an unsupported purpose.")
        if not isinstance(row["model_name"], str) or not row["model_name"].strip() or len(row["model_name"]) > 200:
            raise ValueError("LLM usage export contains an invalid model name.")
        for key in columns[4:10]:
            value = row[key]
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"LLM usage export contains invalid {key}.")
        cost = row["estimated_cost_microusd"]
        if cost is not None and (
            isinstance(cost, bool) or not isinstance(cost, int) or cost < 0
        ):
            raise ValueError("LLM usage export contains invalid estimated_cost_microusd.")
        if not isinstance(row["created_at"], str) or not row["created_at"].strip() or len(row["created_at"]) > 64:
            raise ValueError("LLM usage export contains an invalid timestamp.")
        normalized.append(tuple(row[key] for key in columns))
    if len({row[0] for row in normalized}) != len(normalized):
        raise ValueError("LLM usage export contains duplicate event IDs.")

    initialize_store()
    with database.connection() as destination:
        destination.execute("BEGIN IMMEDIATE")
        for values in normalized:
            destination.execute(
                """INSERT INTO model_usage_events(
                    id,task_id,purpose,model_name,prompt_tokens,completion_tokens,
                    total_duration_ns,load_duration_ns,prompt_eval_duration_ns,
                    eval_duration_ns,estimated_cost_microusd,created_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
                values,
            )
            stored = destination.execute(
                """SELECT task_id,purpose,model_name,prompt_tokens,completion_tokens,
                          total_duration_ns,load_duration_ns,prompt_eval_duration_ns,
                          eval_duration_ns,estimated_cost_microusd,created_at
                   FROM model_usage_events WHERE id=?""", (values[0],)
            ).fetchone()
            if stored is None or tuple(stored) != values[1:]:
                raise RuntimeError("Imported LLM usage event conflicts with module-owned telemetry.")
        if payload["sequence"]:
            current = destination.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='model_usage_events'"
            ).fetchone()
            if current is None:
                destination.execute(
                    "INSERT INTO sqlite_sequence(name,seq) VALUES ('model_usage_events',?)",
                    (payload["sequence"],),
                )
            elif int(current[0]) < payload["sequence"]:
                destination.execute(
                    "UPDATE sqlite_sequence SET seq=? WHERE name='model_usage_events'",
                    (payload["sequence"],),
                )
        integrity = destination.execute("PRAGMA integrity_check").fetchone()
        if integrity is None or integrity[0] != "ok":
            raise RuntimeError("LLM Runtime database integrity check failed after telemetry import.")
    return len(normalized)



def list_usage_events(task_ids: list[int]) -> list[dict[str, Any]]:
    """Read telemetry for caller-supplied external task IDs without joining another module's DB."""
    if not isinstance(task_ids, list) or any(
        isinstance(value, bool) or not isinstance(value, int) or value < 1
        for value in task_ids
    ):
        raise ValueError("task_ids must be a list of positive integers.")
    unique_ids = sorted(set(task_ids))
    if not unique_ids:
        return []
    initialize_store()
    placeholders = ",".join("?" for _ in unique_ids)
    with database.connection() as connection:
        rows = connection.execute(
            f"""SELECT id,task_id,purpose,model_name,prompt_tokens,completion_tokens,
                       total_duration_ns,estimated_cost_microusd,created_at
                FROM model_usage_events WHERE task_id IN ({placeholders})
                ORDER BY id""",
            unique_ids,
        ).fetchall()
    return [dict(row) for row in rows]
