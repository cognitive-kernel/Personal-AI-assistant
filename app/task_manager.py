"""Host compatibility facade backed exclusively by Task Runtime's private database."""
from __future__ import annotations

from functools import wraps
from threading import RLock
from typing import Any, Callable

from app.modules.task_runtime import database as _database
from app.modules.task_runtime.application import manager as _manager
from app.modules.task_runtime.domain.contracts import (
    ACTIVE_STATUSES,
    TERMINAL_STATUSES,
    RETRY_BASE_DELAY_SECONDS,
    RETRY_MAX_DELAY_SECONDS,
    MAX_TASK_TYPE_CHARS,
    MAX_TASK_PAYLOAD_BYTES,
    MAX_TASK_RECORD_BYTES,
    MAX_TASK_PRIORITY,
    MAX_TASK_ATTEMPTS,
    MAX_TASK_DEDUPE_KEY_CHARS,
    TaskManagerError,
    TaskNotFoundError,
    _now,
    _timestamp,
    _json,
    _task,
)

_INITIALIZATION_LOCK = RLock()
_INITIALIZED_DATABASE: Any = None


def initialize_task_store() -> None:
    """Initialize the module-owned queue before Host workers or routes use it."""
    global _INITIALIZED_DATABASE
    with _INITIALIZATION_LOCK:
        _manager.initialize_task_store()
        _INITIALIZED_DATABASE = _database.database_path()


def _ensure_task_store() -> None:
    """Make legacy Host callers safe even when they bypass application startup."""
    global _INITIALIZED_DATABASE
    path = _database.database_path()
    if _INITIALIZED_DATABASE == path and path.is_file():
        return
    with _INITIALIZATION_LOCK:
        path = _database.database_path()
        if _INITIALIZED_DATABASE == path and path.is_file():
            return
        _manager.initialize_task_store()
        _INITIALIZED_DATABASE = path


def _task_api(name: str) -> Callable[..., Any]:
    function = getattr(_manager, name)

    @wraps(function)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        _ensure_task_store()
        return function(*args, **kwargs)

    return wrapped


create_task = _task_api("create_task")
get_task = _task_api("get_task")
get_task_by_dedupe_key = _task_api("get_task_by_dedupe_key")
list_tasks = _task_api("list_tasks")
list_tasks_page = _task_api("list_tasks_page")
list_task_events = _task_api("list_task_events")
list_terminal_task_ids = _task_api("list_terminal_task_ids")
claim_next_task = _task_api("claim_next_task")
_owned_running_task = _task_api("_owned_running_task")
assert_task_owner = _task_api("assert_task_owner")
get_owned_task = _task_api("get_owned_task")
renew_lease = _task_api("renew_lease")
save_checkpoint = _task_api("save_checkpoint")
complete_task = _task_api("complete_task")
fail_task = _task_api("fail_task")
delete_task = _task_api("delete_task")
request_cancel = _task_api("request_cancel")
request_pause = _task_api("request_pause")
resume_task = _task_api("resume_task")
get_worker_control = _task_api("get_worker_control")
update_task_priority = _task_api("update_task_priority")
reschedule_task = _task_api("reschedule_task")

__all__ = [
    "ACTIVE_STATUSES", "TERMINAL_STATUSES", "RETRY_BASE_DELAY_SECONDS", "RETRY_MAX_DELAY_SECONDS",
    "MAX_TASK_TYPE_CHARS", "MAX_TASK_PAYLOAD_BYTES", "MAX_TASK_RECORD_BYTES", "MAX_TASK_PRIORITY",
    "MAX_TASK_ATTEMPTS", "MAX_TASK_DEDUPE_KEY_CHARS", "TaskManagerError", "TaskNotFoundError",
    "initialize_task_store", "create_task", "get_task", "get_task_by_dedupe_key", "list_tasks",
    "list_tasks_page", "list_task_events", "list_terminal_task_ids", "claim_next_task",
    "assert_task_owner", "get_owned_task", "renew_lease", "save_checkpoint", "complete_task",
    "fail_task", "delete_task", "request_cancel", "request_pause", "resume_task",
    "get_worker_control", "update_task_priority", "reschedule_task",
]
