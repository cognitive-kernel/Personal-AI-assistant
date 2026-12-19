"""Compatibility adapter delegating Research tasks to the module-owned API.

The Host worker contract is translated to primitive lease identity. Research
owns checkpointing, model access, and Chat persistence through versioned HTTP
clients; no Host callback or sibling-module implementation is injected.
"""
from __future__ import annotations

from typing import Any

from app.modules.research.api import (
    ChatConversationNotFound,
    ChatUnavailable,
    OllamaUnavailable,
    ResearchTaskInterrupted,
    ResearchTaskValidationError,
    TaskRuntimeUnavailable,
    handle_research_task as _handle_module_task,
    validate_payload as _validate_payload,
)
from app.modules.task_runtime import (
    PermanentTaskError,
    RetryableTaskError,
    TaskInterrupted,
)

RESEARCH_TASK_TYPE = "research.answer"


def validate_payload(payload: dict[str, Any]):
    """Keep the legacy Host import while using Research's public contract."""
    return _validate_payload(payload)


def handle_research_task(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    context: Any,
) -> dict[str, Any]:
    """Translate the Host worker context into Research's versioned task API."""
    del checkpoint  # Research reads and writes checkpoints through Task Runtime HTTP.
    task_id = getattr(context, "task_id", None)
    worker_id = getattr(context, "worker_id", None)
    lease_epoch = getattr(context, "lease_epoch", None)
    if (
        isinstance(task_id, bool)
        or not isinstance(task_id, int)
        or task_id < 1
        or not isinstance(worker_id, str)
        or not worker_id.strip()
        or len(worker_id) > 200
        or isinstance(lease_epoch, bool)
        or not isinstance(lease_epoch, int)
        or lease_epoch < 1
    ):
        raise PermanentTaskError("Research task requires a valid Task Runtime lease identity.")

    try:
        return _handle_module_task(
            payload,
            task_id=task_id,
            worker_id=worker_id,
            lease_epoch=lease_epoch,
        )
    except ResearchTaskInterrupted as exc:
        raise TaskInterrupted("Research task no longer owns the active Task Runtime lease.") from exc
    except ResearchTaskValidationError as exc:
        raise PermanentTaskError(str(exc)) from exc
    except ChatConversationNotFound as exc:
        raise PermanentTaskError("Research conversation no longer exists.") from exc
    except (TaskRuntimeUnavailable, ChatUnavailable) as exc:
        raise RetryableTaskError("A Research dependency is temporarily unavailable.") from exc
    except OllamaUnavailable as exc:
        if exc.retryable:
            raise RetryableTaskError("Research model request failed; retry may succeed.") from exc
        raise PermanentTaskError("Research model request failed due to configuration or policy.") from exc
