"""Host composition bridge for Learning's module-owned task lifecycle."""
from typing import Any

from ....modules.learning.infrastructure.ollama_client import OllamaError
from ....modules.learning.infrastructure.database import learning_connection
from ....modules.learning.infrastructure.task_runtime_adapter import task_runtime
from ....task_worker import PermanentTaskError, RetryableTaskError
from ....modules.learning.api import task_lifecycle as _lifecycle

LEARNING_TASK_TYPE = _lifecycle.LEARNING_TASK_TYPE


def enqueue_learning_task(
    job_id: int,
    *,
    priority: int = 0,
    task_context: Any | None = None,
    expected_task_type: str | None = None,
    expected_payload: dict[str, Any] | None = None,
):
    return _lifecycle.enqueue_learning_task(
        job_id,
        priority=priority,
        task_context=task_context,
        expected_task_type=expected_task_type,
        expected_payload=expected_payload,
        task_runtime=task_runtime,
        learning_connection=learning_connection,
    )


def reconcile_queued_learning_tasks() -> int:
    return _lifecycle.reconcile_queued_learning_tasks(
        task_runtime=task_runtime,
        learning_connection=learning_connection,
        enqueue_task=enqueue_learning_task,
    )


def _record_learning_escalation(
    task_id: int,
    job_id: int,
    reason: str,
    error_summary: str = "",
    task_context: Any | None = None,
    expected_task_type: str | None = None,
    expected_payload: dict[str, Any] | None = None,
):
    return _lifecycle._record_learning_escalation(
        task_id, job_id, reason, error_summary,
        task_context=task_context,
        expected_task_type=expected_task_type,
        expected_payload=expected_payload,
        task_runtime=task_runtime,
        learning_connection=learning_connection,
    )


def list_learning_escalations(status: str = "pending", limit: int = 50):
    return _lifecycle.list_learning_escalations(
        status, limit, task_runtime=task_runtime, learning_connection=learning_connection
    )


def resolve_learning_escalation(escalation_id: int, status: str, review_note: str = ""):
    return _lifecycle.resolve_learning_escalation(
        escalation_id, status, review_note, learning_connection=learning_connection
    )


def cancel_learning_task(job_id: int):
    return _lifecycle.cancel_learning_task(job_id, task_runtime=task_runtime)


def cancel_learning_job(job_id: int):
    return _lifecycle.cancel_learning_job(
        job_id, task_runtime=task_runtime, learning_connection=learning_connection
    )


def handle_learning_job(payload: dict[str, Any], checkpoint: dict[str, Any] | None, context: Any):
    try:
        return _lifecycle.handle_learning_job(
            payload,
            checkpoint,
            context,
            task_runtime=task_runtime,
            learning_connection=learning_connection,
            ollama_error_type=OllamaError,
        )
    except _lifecycle.PermanentLearningTaskError as exc:
        raise PermanentTaskError(str(exc)) from exc
    except _lifecycle.RetryableLearningTaskError as exc:
        raise RetryableTaskError(str(exc)) from exc


__all__ = [
    "LEARNING_TASK_TYPE",
    "enqueue_learning_task",
    "reconcile_queued_learning_tasks",
    "_record_learning_escalation",
    "list_learning_escalations",
    "resolve_learning_escalation",
    "cancel_learning_task",
    "cancel_learning_job",
    "handle_learning_job",
]
