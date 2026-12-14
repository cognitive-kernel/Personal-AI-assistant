"""Host adapter that mounts Task Runtime's public standalone HTTP API."""
from __future__ import annotations

from app import task_manager as _host_task_runtime
from app.modules.learning.api import handle_task_cancelled
from app.modules.task_runtime.api import (
    TaskCreateRequest,
    TaskPriorityRequest,
    TaskScheduleRequest,
    create_router,
    create_task_router,
    get_managed_task_types,
    require_loopback_client,
)


def _on_task_cancelled(task: dict):
    """Pass the Host-owned Task Runtime port to Learning's public callback."""
    return handle_task_cancelled(task, task_runtime=_host_task_runtime)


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
