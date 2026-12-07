"""Learning-owned adapter over the versioned Task Runtime HTTP client."""
from __future__ import annotations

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

__all__ = ["TaskRuntimeAdapter", "task_runtime"]
