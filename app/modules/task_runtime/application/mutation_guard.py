"""Fenced mutation guard for writes to a module-owned domain database."""
from __future__ import annotations

import json
from contextlib import contextmanager
from typing import Any, Callable, Iterator

from ..database import connection
from ..leases import _owned_running_task
from ..locking import mutation_lock
from ..contracts import TaskManagerError


def _validate(
    *,
    task_id: int,
    worker_id: str,
    lease_epoch: int,
    expected_task_type: str,
    expected_payload: dict[str, Any],
) -> dict[str, Any]:
    with connection() as conn:
        row = _owned_running_task(conn, task_id, worker_id, lease_epoch)
        if row["status"] not in {"running", "pause_requested"}:
            raise TaskManagerError("Task mutation guard requires a running or pause-requested task.")
        if row["task_type"] != expected_task_type:
            raise TaskManagerError("Task mutation guard rejected an unexpected task type.")
        try:
            actual_payload = json.loads(row["payload_json"])
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise TaskManagerError("Task mutation guard found an invalid persisted payload.") from exc
        if not isinstance(actual_payload, dict) or actual_payload != expected_payload:
            raise TaskManagerError("Task mutation guard rejected a changed task payload.")
        return dict(row)


@contextmanager
def mutation_guard(
    *,
    task_id: int,
    worker_id: str,
    lease_epoch: int,
    expected_task_type: str,
    expected_payload: dict[str, Any],
) -> Iterator[Callable[[], dict[str, Any]]]:
    """Hold the global task mutation lock across a caller-owned domain transaction.

    The caller must open its domain transaction inside this context and invoke
    the yielded assertion immediately before that transaction commits. If the
    assertion raises, the caller's transaction must roll back.
    """
    if not isinstance(expected_task_type, str) or not expected_task_type.strip():
        raise ValueError("expected_task_type must be non-empty text.")
    if not isinstance(expected_payload, dict):
        raise ValueError("expected_payload must be a JSON object.")

    with mutation_lock():
        _validate(
            task_id=task_id,
            worker_id=worker_id,
            lease_epoch=lease_epoch,
            expected_task_type=expected_task_type,
            expected_payload=expected_payload,
        )

        def assert_current() -> dict[str, Any]:
            return _validate(
                task_id=task_id,
                worker_id=worker_id,
                lease_epoch=lease_epoch,
                expected_task_type=expected_task_type,
                expected_payload=expected_payload,
            )

        yield assert_current
