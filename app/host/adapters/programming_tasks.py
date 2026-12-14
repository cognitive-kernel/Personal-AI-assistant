"""Host compatibility adapter for Programming's module-owned task contract.

The Host TaskWorker continues to call handlers with (payload, checkpoint,
context). This adapter preserves that contract while delegating validation,
LLM work, and persistence to Programming's public API.
"""
from __future__ import annotations

import os
from typing import Any

from app import db
from app.modules.programming.api import (
    PROGRAMMING_TASK_TYPE,
    ProgrammingLLMRuntimeError,
    ProgrammingTaskInterrupted,
    assert_task_owner,
    execute_assistance,
    validate_payload as _validate_payload,
)
from app.modules.task_runtime import PermanentTaskError, RetryableTaskError


def _learning_enabled_from_environment() -> bool:
    value = os.getenv("PROGRAMMING_LEARNING_API_ENABLED", "0").strip().casefold()
    return value in {"1", "true", "yes", "on"}


def _configured_source_limit() -> int:
    try:
        settings = db.get_settings()
    except Exception:
        settings = {}
    value = settings.get("programming_source_max_chars", 12000)
    if isinstance(value, bool) or not isinstance(value, int):
        return 12000
    return value


def validate_payload(payload: dict[str, Any]) -> tuple[str, str]:
    """Validate using the active Host Programming source-size policy."""
    return _validate_payload(payload, max_context_chars=_configured_source_limit())


def handle_programming_task(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    context: Any,
) -> dict[str, Any]:
    """Execute one Programming task through the module's public orchestration API."""
    del checkpoint
    save_checkpoint = getattr(context, "checkpoint", None)
    if not callable(save_checkpoint):
        raise PermanentTaskError("Programming task requires a Host checkpoint-capable context.")

    try:
        instruction, source_context = validate_payload(payload)
    except (ValueError, TypeError, KeyError) as exc:
        save_checkpoint({"phase": "programming_assist_rejected"})
        raise PermanentTaskError(str(exc)) from exc

    save_checkpoint({"phase": "programming_assist_started"})
    try:
        result = execute_assistance(
            {"instruction": instruction, "context": source_context},
            max_context_chars=_configured_source_limit(),
        )
    except ProgrammingLLMRuntimeError as exc:
        save_checkpoint({
            "phase": "programming_assist_provider_unavailable",
            "retryable": bool(exc.retryable),
        })
        if exc.retryable:
            raise RetryableTaskError(
                "Programming model request failed; retry may succeed."
            ) from exc
        raise PermanentTaskError(
            "Programming model request failed due to configuration or policy."
        ) from exc
    except (ValueError, TypeError, KeyError) as exc:
        save_checkpoint({"phase": "programming_assist_rejected"})
        raise PermanentTaskError(str(exc)) from exc

    save_checkpoint({
        "phase": "programming_assist_completed",
        "run_record_id": result.get("run_record_id"),
    })
    return result


__all__ = [
    "PROGRAMMING_TASK_TYPE",
    "ProgrammingLLMRuntimeError",
    "ProgrammingTaskInterrupted",
    "assert_task_owner",
    "handle_programming_task",
    "validate_payload",
]
