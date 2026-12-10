"""Host adapter that mounts Task Runtime's public standalone HTTP API."""
from __future__ import annotations

from app import learning_tasks as _learning_tasks
from app.modules.task_runtime.api import (
    TaskCreateRequest,
    TaskPriorityRequest,
    TaskScheduleRequest,
    create_router,
    create_task_router,
    get_managed_task_types,
    require_loopback_client,
)


def _on_task_cancelled(task: dict) -> None:
    """Synchronize Learning's durable job state after generic task cancellation."""
    if not isinstance(task, dict) or task.get("task_type") != _learning_tasks.LEARNING_TASK_TYPE:
        return
    payload = task.get("payload")
    job_id = payload.get("job_id") if isinstance(payload, dict) else None
    if isinstance(job_id, bool) or not isinstance(job_id, int) or job_id < 1:
        return
    _learning_tasks.cancel_learning_job(job_id)


FEATURE_MANAGED_TASK_TYPES = get_managed_task_types()
router = create_router(on_cancel=_on_task_cancelled)

# Transitional endpoint aliases for existing Host integrations.
for _route in router.routes:
    _endpoint = getattr(_route, "endpoint", None)
    if _endpoint is not None:
        globals()[_route.name] = _endpoint

__all__ = [
    "FEATURE_MANAGED_TASK_TYPES",
    "TaskCreateRequest",
    "TaskPriorityRequest",
    "TaskScheduleRequest",
    "create_router",
    "create_task_router",
    "require_loopback_client",
    "router",
    "create_task",
    "list_tasks",
    "delete_task",
    "get_task_events",
    "get_task",
    "pause_task",
    "resume_task",
    "cancel_task",
    "set_task_priority",
    "reschedule_task",
]
