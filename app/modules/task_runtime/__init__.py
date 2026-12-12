"""Portable task-runtime contracts, serialization primitives, and scheduler."""
from . import database, worker
from .runtime import TaskRuntime
from .worker import TaskWorker, TaskContext, TaskHandler, TaskInterrupted, RetryableTaskError, PermanentTaskError, HTTPTaskEndpoint, is_retryable_task_error
from .mutation_guard import mutation_guard
from .legacy_import import LegacyImportError, import_legacy_learning_database
from .manager import (
    initialize_task_store, create_task, get_task, get_task_by_dedupe_key,
    list_tasks, list_tasks_page, list_task_events, list_terminal_task_ids,
    _owned_running_task, claim_next_task, assert_task_owner, get_owned_task, renew_lease, save_checkpoint,
    complete_task, fail_task, delete_task, request_cancel, request_pause,
    resume_task, get_worker_control, update_task_priority, reschedule_task,
)
from .contracts import (
    ACTIVE_STATUSES, TERMINAL_STATUSES, RETRY_BASE_DELAY_SECONDS,
    RETRY_MAX_DELAY_SECONDS, MAX_TASK_TYPE_CHARS, MAX_TASK_PAYLOAD_BYTES,
    MAX_TASK_RECORD_BYTES, MAX_TASK_PRIORITY, MAX_TASK_ATTEMPTS,
    MAX_TASK_DEDUPE_KEY_CHARS, TaskManagerError, TaskNotFoundError,
    _now, _timestamp, _json, _task, encode_page_cursor, decode_page_cursor,
)

__all__ = [
    "ACTIVE_STATUSES", "TERMINAL_STATUSES", "RETRY_BASE_DELAY_SECONDS",
    "RETRY_MAX_DELAY_SECONDS", "MAX_TASK_TYPE_CHARS", "MAX_TASK_PAYLOAD_BYTES",
    "MAX_TASK_RECORD_BYTES", "MAX_TASK_PRIORITY", "MAX_TASK_ATTEMPTS",
    "MAX_TASK_DEDUPE_KEY_CHARS", "TaskManagerError", "TaskNotFoundError", "encode_page_cursor", "decode_page_cursor", "initialize_task_store", "create_task", "get_task", "get_task_by_dedupe_key", "list_tasks", "list_tasks_page", "list_task_events", "list_terminal_task_ids", "_owned_running_task", "claim_next_task", "assert_task_owner", "get_owned_task", "renew_lease", "save_checkpoint", "complete_task", "fail_task", "delete_task", "request_cancel", "request_pause", "resume_task", "get_worker_control", "update_task_priority", "reschedule_task", "mutation_guard", "LegacyImportError", "import_legacy_learning_database", "TaskWorker", "TaskContext", "TaskHandler", "TaskInterrupted", "RetryableTaskError", "PermanentTaskError", "HTTPTaskEndpoint", "is_retryable_task_error", "TaskRuntime", "database", "worker",
]

def database_path():
    """Return the private Task Runtime database path through the module API."""
    return database.database_path()


__all__.append("database_path")
