"""Host composition adapter for the portable Task Runtime worker."""

from __future__ import annotations

from app import task_manager, usage_metrics
from app.modules.task_runtime.application import worker as _portable_worker
from app.modules.task_runtime.application.worker import (
    PermanentTaskError,
    RetryableTaskError,
    TaskContext,
    TaskHandler,
    TaskInterrupted,
    TaskWorker as _PortableTaskWorker,
    is_retryable_task_error,
)

# Preserve the legacy monkeypatch surface while keeping worker behavior in the
# portable module. These are module objects, not duplicated implementations.
logger = _portable_worker.logger
sqlite3 = _portable_worker.sqlite3
threading = _portable_worker.threading
time = _portable_worker.time
_is_transient_sqlite_lock_error = _portable_worker._is_transient_sqlite_lock_error
TaskManagerError = task_manager.TaskManagerError


class TaskWorker(_PortableTaskWorker):
    """Bind the portable worker to Host-owned usage telemetry and queue facade."""

    def __init__(
        self,
        worker_id: str,
        handlers: dict[str, TaskHandler],
        *,
        lease_seconds: int = 300,
        restrict_task_types: bool = False,
        exclude_task_types: tuple[str, ...] | None = None,
        **kwargs,
    ) -> None:
        kwargs.setdefault("queue_api", task_manager)
        kwargs.setdefault("usage_capture", usage_metrics.capture_task)
        super().__init__(
            worker_id,
            handlers,
            lease_seconds=lease_seconds,
            restrict_task_types=restrict_task_types,
            exclude_task_types=exclude_task_types,
            **kwargs,
        )


__all__ = [
    "PermanentTaskError",
    "RetryableTaskError",
    "TaskContext",
    "TaskHandler",
    "TaskInterrupted",
    "TaskManagerError",
    "TaskWorker",
    "is_retryable_task_error",
    "logger",
    "sqlite3",
    "threading",
    "time",
    "task_manager",
    "usage_metrics",
    "_is_transient_sqlite_lock_error",
]
