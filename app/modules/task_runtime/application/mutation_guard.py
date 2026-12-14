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
    owned_task_provider: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if owned_task_provider is None:
        with connection() as conn:
            row = _owned_running_task(conn, task_id, worker_id, lease_epoch)
        values = dict(row)
        try:
            actual_payload = json.loads(values["payload_json"])
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise TaskManagerError("Task mutation guard found an invalid persisted payload.") from exc
    else:
        # Host-composed workers can inject a local Task Runtime implementation.
        # Validate through that same owner instead of silently consulting the
        # package-default database, which may be a different queue instance.
        row = owned_task_provider(task_id, worker_id, lease_epoch=lease_epoch)
        if not isinstance(row, dict):
            raise TaskManagerError("Task mutation guard received an invalid ownership record.")
        values = dict(row)
        actual_payload = values.get("payload")
    if values["status"] != "running":
        raise TaskManagerError("Task mutation guard requires an actively running task.")
    if values["task_type"] != expected_task_type:
        raise TaskManagerError("Task mutation guard rejected an unexpected task type.")
    if not isinstance(actual_payload, dict) or actual_payload != expected_payload:
        raise TaskManagerError("Task mutation guard rejected a changed task payload.")
    return values


@contextmanager
def mutation_guard(
    *,
    task_id: int,
    worker_id: str,
    lease_epoch: int,
    expected_task_type: str,
    expected_payload: dict[str, Any],
    owned_task_provider: Callable[..., dict[str, Any]] | None = None,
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
            owned_task_provider=owned_task_provider,
        )

        def assert_current() -> dict[str, Any]:
            return _validate(
                task_id=task_id,
                worker_id=worker_id,
                lease_epoch=lease_epoch,
                expected_task_type=expected_task_type,
                expected_payload=expected_payload,
                owned_task_provider=owned_task_provider,
            )

        yield assert_current
