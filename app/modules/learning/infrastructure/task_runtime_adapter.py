"""Learning-owned adapter over the versioned Task Runtime HTTP client."""
from __future__ import annotations

from contextlib import contextmanager

from typing import Any

from . import task_runtime_client


class TaskRuntimeAdapter:
    """Expose the narrow task lifecycle protocol without importing Host code."""

    TERMINAL_STATUSES = frozenset({"cancelled", "succeeded", "failed"})

    def create_task(
        self,
        task_type: str,
        payload: dict[str, Any],
        *,
        priority: int = 0,
        max_attempts: int = 3,
        dedupe_key: str,
        task_context: Any | None = None,
        expected_task_type: str | None = None,
        expected_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        return task_runtime_client.create_managed_task(
            task_type,
            payload,
            priority=priority,
            max_attempts=max_attempts,
            dedupe_key=dedupe_key,
            task_context=task_context,
            expected_task_type=expected_task_type,
            expected_payload=expected_payload,
        )

    def get_task_by_dedupe_key(self, dedupe_key: str) -> dict[str, Any] | None:
        return task_runtime_client.get_task_by_dedupe_key(dedupe_key)

    def get_task(self, task_id: int) -> dict[str, Any] | None:
        return task_runtime_client.get_task(task_id)

    def request_cancel(self, task_id: int) -> dict[str, Any] | None:
        return task_runtime_client.request_cancel(task_id)


task_runtime = TaskRuntimeAdapter()

__all__ = ["TaskRuntimeAdapter", "task_runtime", "LearningTaskInterrupted", "RemoteTaskContext"]


class LearningTaskInterrupted(RuntimeError):
    """The remote Task Runtime lease no longer belongs to this Learning worker."""


class RemoteTaskContext:
    """Task context backed exclusively by the versioned Task Runtime HTTP contract."""

    def __init__(self, *, task_id, worker_id, lease_epoch, task_type, payload, checkpoint=None):
        self.task_id = int(task_id)
        self.worker_id = str(worker_id)
        self.lease_epoch = int(lease_epoch)
        self.task_type = str(task_type)
        self.payload = dict(payload)
        self.checkpoint_data = dict(checkpoint or {})

    def _current_task(self):
        task = task_runtime_client.get_task(self.task_id)
        if not isinstance(task, dict):
            raise task_runtime_client.TaskRuntimeUnavailable(
                "Task Runtime could not verify the Learning task lease."
            )
        return task

    def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
        task = self._current_task()
        owner = task.get("worker_id", task.get("lease_owner"))
        if (
            task.get("status") != "running"
            or str(owner or "") != self.worker_id
            or int(task.get("lease_epoch") or 0) != self.lease_epoch
        ):
            raise LearningTaskInterrupted("Learning task lease is no longer current.")
        if expected_task_type and task.get("task_type") != expected_task_type:
            raise LearningTaskInterrupted("Learning task type changed during execution.")
        if expected_payload is not None and task.get("payload") != expected_payload:
            raise LearningTaskInterrupted("Learning task payload changed during execution.")
        return task

    def checkpoint(self, checkpoint):
        result = task_runtime_client.save_checkpoint(
            self.task_id, self.worker_id, self.lease_epoch, checkpoint
        )
        self.checkpoint_data = dict(checkpoint)
        return result

    def control_status(self):
        task = self._current_task()
        status = str(task.get("status") or "")
        if status in {"cancelled", "paused"}:
            raise LearningTaskInterrupted("Learning task was interrupted by Task Runtime.")
        return status

    @contextmanager
    def mutation_guard(self, *, expected_task_type=None, expected_payload=None):
        def assert_current():
            return self.assert_current(
                expected_task_type=expected_task_type,
                expected_payload=expected_payload,
            )

        assert_current()
        try:
            yield assert_current
        finally:
            assert_current()


