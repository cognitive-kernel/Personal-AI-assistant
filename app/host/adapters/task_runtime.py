"""Host adapter binding the portable scheduler to the application's task worker."""
from __future__ import annotations

import threading  # Compatibility surface for legacy test/integration monkeypatches.

from .task_worker import PermanentTaskError, TaskContext, TaskHandler, TaskWorker
from ...modules.task_runtime import TaskRuntime as _PortableTaskRuntime


def reject_unregistered_task(
    _payload: dict,
    _checkpoint: dict | None,
    _context: TaskContext,
) -> dict:
    """Fail unknown task types explicitly; never acknowledge them as successful."""
    raise PermanentTaskError("No registered handler exists for this task type.")


class TaskRuntime(_PortableTaskRuntime):
    """Bind the portable scheduler to the Host's durable TaskWorker."""

    def __init__(self, handlers: dict[str, TaskHandler], **kwargs):
        super().__init__(handlers, worker_factory=TaskWorker, **kwargs)
