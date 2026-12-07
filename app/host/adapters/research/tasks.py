"""Host task-handler adapter; only primitive task identity crosses into Research."""
from __future__ import annotations

from typing import Any

from app.modules.research.api import (
    ChatUnavailable,
    OllamaUnavailable,
    ResearchTaskInterrupted,
    ResearchTaskValidationError,
    TaskRuntimeUnavailable,
    handle_research_task as _handle_research_task,
)
from app.modules.task_runtime import (
    PermanentTaskError,
    RetryableTaskError,
    TaskContext,
    TaskInterrupted,
)

RESEARCH_TASK_TYPE = "research.answer"


def handle_research_task(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    context: TaskContext,
) -> dict[str, Any]:
    try:
        return _handle_research_task(
            payload,
            task_id=context.task_id,
            worker_id=context.worker_id,
            lease_epoch=context.lease_epoch,
        )
    except ResearchTaskValidationError as exc:
        raise PermanentTaskError(str(exc)) from exc
    except ResearchTaskInterrupted as exc:
        raise TaskInterrupted(str(exc)) from exc
    except (TaskRuntimeUnavailable, ChatUnavailable) as exc:
        raise RetryableTaskError("Research external service is temporarily unavailable.") from exc
    except OllamaUnavailable as exc:
        error_type = RetryableTaskError if getattr(exc, "retryable", False) else PermanentTaskError
        raise error_type("Research model request failed.") from exc
