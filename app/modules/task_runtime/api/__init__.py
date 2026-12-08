"""Optional HTTP API for Task Runtime, loaded lazily."""

__all__ = [
    "TaskCreateRequest",
    "ManagedTaskCreateRequest",
    "TaskCheckpointRequest",
    "TaskPriorityRequest",
    "TaskScheduleRequest",
    "create_task_router",
    "require_loopback_client",
    "get_managed_task_types",
]


def __getattr__(name: str):
    if name in {
        "TaskCreateRequest",
        "ManagedTaskCreateRequest",
        "TaskCheckpointRequest",
        "TaskPriorityRequest",
        "TaskScheduleRequest",
        "create_task_router",
    }:
        from . import routes

        value = getattr(routes, name)
    elif name == "require_loopback_client":
        from .security import require_loopback_client

        value = require_loopback_client
    elif name == "get_managed_task_types":
        from .config import get_managed_task_types

        value = get_managed_task_types
    else:
        raise AttributeError(name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
