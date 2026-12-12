"""Host compatibility facade for Learning task lifecycle operations."""
from __future__ import annotations

from importlib import import_module
from typing import Any

from .modules.learning.api import task_lifecycle as _lifecycle

# The Host adapter replaces its module entry with the composed implementation;
# import the resulting module object rather than expecting an internal export.
_learning_service = import_module("app.host.adapters.learning.service")


def enqueue_learning_task(
    job_id: int,
    *,
    priority: int = 0,
    task_context: Any | None = None,
    expected_task_type: str | None = None,
    expected_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Enqueue through the Host-composed local Task Runtime adapter."""
    return _learning_service._enqueue_learning_job(
        job_id,
        priority=priority,
        task_context=task_context,
        expected_task_type=expected_task_type,
        expected_payload=expected_payload,
    )


def cancel_learning_job(job_id: int) -> bool:
    """Synchronize cancellation through the Host-composed Task Runtime adapter."""
    return bool(_learning_service._cancel_learning_job_task(job_id))


def __getattr__(name: str):
    """Preserve the rest of the public Learning lifecycle compatibility API."""
    return getattr(_lifecycle, name)


__all__ = [
    "enqueue_learning_task",
    "cancel_learning_job",
    "LEARNING_TASK_TYPE",
    "LEARNING_PRACTICAL_TASK_TYPE",
]
