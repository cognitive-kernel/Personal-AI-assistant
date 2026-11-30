"""Standalone, best-effort numeric model-usage telemetry for LLM Runtime."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import logging
import math
import sqlite3
from typing import Any, Iterator
from pathlib import Path

from . import database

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
        return True
    except Exception as exc:
        logger.warning("Model usage telemetry could not be stored (%s).", type(exc).__name__)
        return False


def import_legacy_learning_metrics(source_path: str) -> int:
    """Idempotently transfer old Learning telemetry without cross-database ATTACH."""
    initialize_store()
    source_uri = Path(source_path).resolve().as_uri() + "?mode=ro"
    with sqlite3.connect(source_uri, uri=True, timeout=10) as legacy:
        legacy.row_factory = sqlite3.Row
        exists = legacy.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='model_usage_events'"
        ).fetchone()
        if exists is None:
            return 0
        rows = legacy.execute(
            """SELECT id,task_id,purpose,model_name,prompt_tokens,completion_tokens,
                      total_duration_ns,load_duration_ns,prompt_eval_duration_ns,
                      eval_duration_ns,estimated_cost_microusd,created_at
               FROM model_usage_events ORDER BY id"""
        ).fetchall()
        sequence_row = legacy.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='model_usage_events'"
        ).fetchone()
        old_sequence = int(sequence_row[0]) if sequence_row else 0
    with database.connection() as destination:
        destination.execute("BEGIN IMMEDIATE")
        for row in rows:
            values = tuple(row[key] for key in (
                "id","task_id","purpose","model_name","prompt_tokens","completion_tokens",
                "total_duration_ns","load_duration_ns","prompt_eval_duration_ns",
                "eval_duration_ns","estimated_cost_microusd","created_at",
            ))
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
                   FROM model_usage_events WHERE id=?""", (row["id"],)
            ).fetchone()
            if stored is None or tuple(stored) != values[1:]:
                raise RuntimeError("Legacy model usage row conflicts with LLM Runtime data.")
        if old_sequence:
            current = destination.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='model_usage_events'"
            ).fetchone()
            if current is None:
                destination.execute(
                    "INSERT INTO sqlite_sequence(name,seq) VALUES ('model_usage_events',?)",
                    (old_sequence,),
                )
            elif int(current[0]) < old_sequence:
                destination.execute(
                    "UPDATE sqlite_sequence SET seq=? WHERE name='model_usage_events'",
                    (old_sequence,),
                )
        integrity = destination.execute("PRAGMA integrity_check").fetchone()
        if integrity is None or integrity[0] != "ok":
            raise RuntimeError("LLM Runtime database integrity check failed after telemetry import.")
    return len(rows)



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
