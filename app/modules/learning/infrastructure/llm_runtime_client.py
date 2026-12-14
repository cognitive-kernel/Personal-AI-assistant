"""Versioned exchange-file client for optional LLM Runtime usage telemetry."""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

_FORMAT = "llm-usage-export"
_VERSION = 1
_MAX_BYTES = 20 * 1024 * 1024
_MAX_RECORDS = 100000
_PURPOSES = {"chat", "learning", "programming", "factual_review", "research_plan"}
_COLUMNS = {
    "id", "task_id", "purpose", "model_name", "prompt_tokens", "completion_tokens",
    "total_duration_ns", "load_duration_ns", "prompt_eval_duration_ns",
    "eval_duration_ns", "estimated_cost_microusd", "created_at",
}
_DEFAULT_PATH = "~/.llm-runtime/usage-export.v1.json"


def list_usage_events(task_ids: list[int]) -> list[dict[str, Any]]:
    """Read only validated events for requested external task IDs; unavailable means no metrics."""
    if not isinstance(task_ids, list) or any(
        isinstance(value, bool) or not isinstance(value, int) or value < 1
        for value in task_ids
    ):
        raise ValueError("task_ids must be a list of positive integers.")
    wanted = set(task_ids)
    if not wanted:
        return []
    candidate = Path(os.environ.get("LLM_USAGE_EXPORT_PATH", _DEFAULT_PATH)).expanduser()
    try:
        if candidate.is_symlink():
            return []
        info = candidate.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_BYTES:
            return []
        payload = json.loads(candidate.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        return []
    if (
        not isinstance(payload, dict)
        or set(payload) != {"format", "version", "records", "sequence"}
        or payload.get("format") != _FORMAT
        or payload.get("version") != _VERSION
        or not isinstance(payload.get("records"), list)
        or len(payload["records"]) > _MAX_RECORDS
        or isinstance(payload.get("sequence"), bool)
        or not isinstance(payload.get("sequence"), int)
        or payload["sequence"] < 0
    ):
        return []

    events: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    for row in payload["records"]:
        if not isinstance(row, dict) or set(row) != _COLUMNS:
            return []
        event_id, task_id = row["id"], row["task_id"]
        if (
            isinstance(event_id, bool) or not isinstance(event_id, int) or event_id < 1
            or isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1
            or event_id in seen_ids
            or row["purpose"] not in _PURPOSES
            or not isinstance(row["model_name"], str)
            or not row["model_name"].strip() or len(row["model_name"]) > 200
            or not isinstance(row["created_at"], str)
            or not row["created_at"].strip() or len(row["created_at"]) > 64
        ):
            return []
        seen_ids.add(event_id)
        for key in (
            "prompt_tokens", "completion_tokens", "total_duration_ns",
            "load_duration_ns", "prompt_eval_duration_ns", "eval_duration_ns",
        ):
            value = row[key]
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                return []
        cost = row["estimated_cost_microusd"]
        if cost is not None and (
            isinstance(cost, bool) or not isinstance(cost, int) or cost < 0
        ):
            return []
        if task_id in wanted:
            events.append(dict(row))
    return events
