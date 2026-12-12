"""Host compatibility facade for Learning task lifecycle operations."""
from __future__ import annotations

from importlib import import_module
from typing import Any, Callable

from .modules.learning.api import task_lifecycle as _lifecycle
from .modules.learning.api import learning_service as _learning
from . import task_manager as _host_task_manager

# The Host adapter replaces its module entry with the composed implementation;
# import the resulting module object rather than expecting an internal export.
_learning_service = import_module("app.host.adapters.learning.service")


def _resolve_host_ports(*, task_runtime=None, task_manager=None, learning_connection=None):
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
    """Enqueue through the Host-composed Task Runtime, retaining injection seams."""
    runtime, connection = _resolve_host_ports(
        task_runtime=task_runtime,
        task_manager=task_manager,
        learning_connection=learning_connection,
    )
    if task_runtime is not None or task_manager is not None or learning_connection is not None:
        return _lifecycle.enqueue_learning_task(
            job_id,
            priority=priority,
            task_context=task_context,
            expected_task_type=expected_task_type,
            expected_payload=expected_payload,
            task_runtime=runtime,
            learning_connection=connection,
        )
    return _learning_service._enqueue_learning_job(
        job_id,
        priority=priority,
        task_context=task_context,
        expected_task_type=expected_task_type,
        expected_payload=expected_payload,
    )


def cancel_learning_job(
    job_id: int,
    *,
    task_runtime: Any | None = None,
    task_manager: Any | None = None,
    learning_connection: Callable[[], Any] | None = None,
):
    """Synchronize cancellation with the same Task Runtime that owns the job."""
    runtime, connection = _resolve_host_ports(
        task_runtime=task_runtime,
        task_manager=task_manager,
        learning_connection=learning_connection,
    )
    if task_runtime is not None or task_manager is not None or learning_connection is not None:
        return _lifecycle.cancel_learning_job(
            job_id,
            task_runtime=runtime,
            learning_connection=connection,
        )
    return _learning_service._cancel_learning_job_task(job_id)


def reconcile_queued_learning_tasks(
    *,
    task_runtime: Any | None = None,
    task_manager: Any | None = None,
    learning_connection: Callable[[], Any] | None = None,
    enqueue_task=None,
) -> int:
    runtime, connection = _resolve_host_ports(
        task_runtime=task_runtime,
        task_manager=task_manager,
        learning_connection=learning_connection,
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
    runtime, connection = _resolve_host_ports(
        task_runtime=task_runtime,
        task_manager=task_manager,
        learning_connection=learning_connection,
    )
    return _lifecycle.list_learning_escalations(
        status,
        limit,
        task_runtime=runtime,
        learning_connection=connection,
    )


def resolve_learning_escalation(*args, **kwargs):
    if kwargs.get("learning_connection") is None:
        kwargs["learning_connection"] = _learning.learning_connection
    return _lifecycle.resolve_learning_escalation(*args, **kwargs)


def __getattr__(name: str):
    """Preserve the rest of the public Learning lifecycle compatibility API."""
    return getattr(_lifecycle, name)


__all__ = [
    "enqueue_learning_task",
    "cancel_learning_job",
    "reconcile_queued_learning_tasks",
    "list_learning_escalations",
    "resolve_learning_escalation",
    "LEARNING_TASK_TYPE",
    "LEARNING_PRACTICAL_TASK_TYPE",
]
