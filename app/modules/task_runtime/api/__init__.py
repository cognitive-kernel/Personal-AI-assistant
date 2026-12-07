"""Optional HTTP API for Task Runtime, loaded lazily."""
from importlib import import_module

_EXPORTS = {
    "TaskCreateRequest": (".routes", "TaskCreateRequest"),
    "ManagedTaskCreateRequest": (".routes", "ManagedTaskCreateRequest"),
    "TaskCheckpointRequest": (".routes", "TaskCheckpointRequest"),
    "TaskPriorityRequest": (".routes", "TaskPriorityRequest"),
    "TaskScheduleRequest": (".routes", "TaskScheduleRequest"),
    "create_task_router": (".routes", "create_task_router"),
    "require_loopback_client": (".security", "require_loopback_client"),
    "get_managed_task_types": (".config", "get_managed_task_types"),
}

__all__ = list(_EXPORTS)


def __getattr__(name: str):
    target = _EXPORTS.get(name)
    if target is None:
        raise AttributeError(name)
    module_name, attribute = target
    return getattr(import_module(module_name, __name__), attribute)
