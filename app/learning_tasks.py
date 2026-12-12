"""Host compatibility facade for Learning task lifecycle operations."""
from __future__ import annotations

from typing import Any, Callable

from . import task_manager as _host_task_manager
from .modules.learning.api import learning_service as _learning
from .modules.learning.api import task_lifecycle as _lifecycle


def _resolve_task_ports(task_runtime=None, learning_connection=None, *, task_manager=None):
    """Resolve local Host ports while preserving explicit dependency injection."""
    selected_runtime = task_runtime if task_runtime is not None else task_manager
    if selected_runtime is None:
        selected_runtime = _host_task_manager
    selected_connection = learning_connection or _learning.learning_connection
    return selected_runtime, selected_connection


def enqueue_learning_task(
    job_id: int,
    *,
    priority: int = 0,
    task_context: Any | None = None,
    expected_task_type: str | None = None,
    expected_payload: dict[str, Any] | None = None,
    task_runtime: Any | None = None,
    task_manager: Any | None = None,
    learning_connection: Callable[[], Any] | None = None,
) -> dict[str, Any]:
    runtime, connection = _resolve_task_ports(
        task_runtime, learning_connection, task_manager=task_manager
    )
    return _lifecycle.enqueue_learning_task(
        job_id,
        priority=priority,
        task_context=task_context,
        expected_task_type=expected_task_type,
        expected_payload=expected_payload,
        task_runtime=runtime,
        learning_connection=connection,
    )


def cancel_learning_task(
    job_id: int,
    *,
    task_runtime: Any | None = None,
    task_manager: Any | None = None,
):
    runtime, _connection = _resolve_task_ports(task_runtime, None, task_manager=task_manager)
    return _lifecycle.cancel_learning_task(job_id, task_runtime=runtime)


def cancel_learning_job(
    job_id: int,
    *,
    task_runtime: Any | None = None,
    task_manager: Any | None = None,
    learning_connection: Callable[[], Any] | None = None,
):
    runtime, connection = _resolve_task_ports(
        task_runtime, learning_connection, task_manager=task_manager
    )
    return _lifecycle.cancel_learning_job(
        job_id, task_runtime=runtime, learning_connection=connection
    )


def reconcile_queued_learning_tasks(
    *,
    task_runtime: Any | None = None,
    task_manager: Any | None = None,
    learning_connection: Callable[[], Any] | None = None,
    enqueue_task=None,
) -> int:
    runtime, connection = _resolve_task_ports(
        task_runtime, learning_connection, task_manager=task_manager
    )
    selected_enqueue = enqueue_task if enqueue_task is not None else enqueue_learning_task
    return _lifecycle.reconcile_queued_learning_tasks(
        task_runtime=runtime,
        learning_connection=connection,
        enqueue_task=selected_enqueue,
    )


def list_learning_escalations(
    status: str = "pending",
    limit: int = 50,
    *,
    task_runtime: Any | None = None,
    task_manager: Any | None = None,
    learning_connection: Callable[[], Any] | None = None,
):
    runtime, connection = _resolve_task_ports(
        task_runtime, learning_connection, task_manager=task_manager
    )
    return _lifecycle.list_learning_escalations(
        status,
        limit,
        task_runtime=runtime,
        learning_connection=connection,
    )


def resolve_learning_escalation(
    *args,
    task_runtime: Any | None = None,
    task_manager: Any | None = None,
    learning_connection: Callable[[], Any] | None = None,
    **kwargs,
):
    _runtime, connection = _resolve_task_ports(
        task_runtime, learning_connection, task_manager=task_manager
    )
    return _lifecycle.resolve_learning_escalation(
        *args, learning_connection=connection, **kwargs
    )


def __getattr__(name: str):
    """Preserve the rest of the public Learning lifecycle compatibility API."""
    return getattr(_lifecycle, name)


__all__ = [
    "enqueue_learning_task",
    "cancel_learning_task",
    "cancel_learning_job",
    "reconcile_queued_learning_tasks",
    "list_learning_escalations",
    "resolve_learning_escalation",
    "LEARNING_TASK_TYPE",
    "LEARNING_PRACTICAL_TASK_TYPE",
]
