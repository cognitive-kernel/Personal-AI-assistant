"""Host-owned worker adapter for Programming; only plain configuration and task IDs cross this boundary."""
from __future__ import annotations

import os
from typing import Any

from ...config import defaults
from ...db import get_settings
from ...task_worker import PermanentTaskError, RetryableTaskError, TaskContext
from ...modules.programming import PROGRAMMING_TASK_TYPE, validate_payload as _validate_payload
from ...modules.programming.adapters.llm_runtime import ProgrammingLLMRuntimeError
from ...modules.programming.orchestration import execute_assistance

# Host composition points module-owned HTTP clients at the versioned router mounted locally.
os.environ.setdefault("PROGRAMMING_LLM_API_BASE_URL", f"http://127.0.0.1:{defaults.port}")
os.environ.setdefault("PROGRAMMING_LEARNING_API_BASE_URL", f"http://127.0.0.1:{defaults.port}")


def _learning_enabled_from_environment() -> bool:
    value = os.getenv("PROGRAMMING_LEARNING_API_ENABLED", "0").strip().casefold()
    return value in {"1", "true", "yes", "on"}


__all__ = ["PROGRAMMING_TASK_TYPE", "validate_payload", "handle_programming_task"]


def validate_payload(payload: dict[str, Any]) -> tuple[str, str]:
    """Pass the Host's numeric limit as configuration data; validation stays module-owned."""
    limit = int(get_settings().get("programming_source_max_chars", 12000))
    return _validate_payload(payload, max_context_chars=limit)


def handle_programming_task(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    context: TaskContext,
) -> dict[str, Any]:
    del checkpoint
    limit = int(get_settings().get("programming_source_max_chars", 12000))
    context.checkpoint({"phase": "programming_assist_started"})
    try:
        result = execute_assistance(payload, max_context_chars=limit)
    except (ValueError, TypeError, KeyError) as exc:
        context.checkpoint({"phase": "programming_assist_rejected"})
        raise PermanentTaskError(str(exc)) from exc
    except ProgrammingLLMRuntimeError as exc:
        context.checkpoint({
            "phase": "programming_assist_provider_unavailable",
            "retryable": exc.retryable,
        })
        if exc.retryable:
            raise RetryableTaskError("Programming model request failed; retry may succeed.") from exc
        raise PermanentTaskError("Programming model configuration or policy is invalid.") from exc
    context.checkpoint({
        "phase": "programming_assist_completed",
        "run_record_id": result.get("run_record_id"),
    })
    return result
