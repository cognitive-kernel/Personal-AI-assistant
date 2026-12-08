"""Stable compatibility contracts backed by Task Runtime's domain primitives."""
from __future__ import annotations

from typing import Any
from datetime import datetime

from .domain.contracts import (
    ACTIVE_STATUSES,
    TERMINAL_STATUSES,
    RETRY_BASE_DELAY_SECONDS,
    RETRY_MAX_DELAY_SECONDS,
    MAX_TASK_TYPE_CHARS,
    MAX_TASK_PAYLOAD_BYTES,
    MAX_TASK_RECORD_BYTES,
    MAX_TASK_PRIORITY,
    MAX_TASK_ATTEMPTS,
    MAX_TASK_DEDUPE_KEY_CHARS,
    TaskManagerError,
    TaskNotFoundError,
    _now as _domain_now,
    _timestamp as _domain_timestamp,
    _json as _domain_json,
    _task,
    encode_page_cursor,
    decode_page_cursor,
)


def _now() -> datetime:
    """Expose a patchable clock for the stable Task Runtime compatibility API."""
    return _domain_now()


def _timestamp(value: datetime | None = None) -> str:
    """Keep clock overrides coherent across task creation, claiming, and lease updates."""
    return _domain_timestamp(_now() if value is None else value)


def _json(
    value: Any,
    *,
    max_bytes: int | None = None,
    field_name: str = "Task data",
) -> str:
    """Apply the current public record-size limit while retaining explicit field bounds."""
    effective_limit = MAX_TASK_RECORD_BYTES if max_bytes is None else max_bytes
    return _domain_json(value, max_bytes=effective_limit, field_name=field_name)


__all__ = [
    "ACTIVE_STATUSES",
    "TERMINAL_STATUSES",
    "RETRY_BASE_DELAY_SECONDS",
    "RETRY_MAX_DELAY_SECONDS",
    "MAX_TASK_TYPE_CHARS",
    "MAX_TASK_PAYLOAD_BYTES",
    "MAX_TASK_RECORD_BYTES",
    "MAX_TASK_PRIORITY",
    "MAX_TASK_ATTEMPTS",
    "MAX_TASK_DEDUPE_KEY_CHARS",
    "TaskManagerError",
    "TaskNotFoundError",
    "encode_page_cursor",
    "decode_page_cursor",
]
