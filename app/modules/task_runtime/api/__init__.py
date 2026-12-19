"""Public, lazily-loaded Task Runtime HTTP API."""
__all__ = [
    "TaskCreateRequest",
    "ManagedTaskCreateRequest",
    "TaskCheckpointRequest",
    "TaskPriorityRequest",
    "TaskScheduleRequest",
    "create_task_router",
    "create_router",
    "create_app",
    "require_loopback_client",
    "get_managed_task_types",
    "start_workers",
    "start_worker_lanes",
    "start_workers_from_environment",
    "get_storage_contract",
    "stop_workers",
    "workers_running",
    "workers_healthy",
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
        from .routes import (
            TaskCreateRequest,
            ManagedTaskCreateRequest,
            TaskCheckpointRequest,
            TaskPriorityRequest,
            TaskScheduleRequest,
            create_task_router,
        )
        value = {
            "TaskCreateRequest": TaskCreateRequest,
            "ManagedTaskCreateRequest": ManagedTaskCreateRequest,
            "TaskCheckpointRequest": TaskCheckpointRequest,
            "TaskPriorityRequest": TaskPriorityRequest,
            "TaskScheduleRequest": TaskScheduleRequest,
            "create_task_router": create_task_router,
        }[name]
    elif name in {"create_router", "create_app"}:
        from .bootstrap import create_router, create_app
        value = {"create_router": create_router, "create_app": create_app}[name]
    elif name == "require_loopback_client":
        from .security import require_loopback_client
        value = require_loopback_client
    elif name == "get_managed_task_types":
        from .config import get_managed_task_types
        value = get_managed_task_types
    elif name == "get_storage_contract":
        from ..infrastructure.database import database_path
        from ..infrastructure.migrations import TASK_RUNTIME_MIGRATIONS
        value = lambda: {
            "database_path": str(database_path()),
            "migration_table": "module_schema_migrations",
            "migrations": TASK_RUNTIME_MIGRATIONS,
        }
    elif name in {"start_workers", "start_worker_lanes", "start_workers_from_environment", "stop_workers", "workers_running", "workers_healthy"}:
        from .worker_service import start_workers, start_worker_lanes, start_workers_from_environment, stop_workers, workers_running, workers_healthy
        value = {"start_workers": start_workers, "start_worker_lanes": start_worker_lanes, "start_workers_from_environment": start_workers_from_environment, "stop_workers": stop_workers, "workers_running": workers_running, "workers_healthy": workers_healthy}[name]
    else:
        raise AttributeError(name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
