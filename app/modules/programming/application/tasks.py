"""Programming task execution with module-owned Task Runtime and LLM clients."""
from __future__ import annotations

from typing import Any

from ..adapters.llm_runtime import ProgrammingLLMRuntimeError
from ..infrastructure import task_runtime_client
from .orchestration import execute_assistance


class ProgrammingTaskInterrupted(RuntimeError):
    """The Task Runtime lease was lost or a pause/cancellation was settled."""


def assert_task_owner(*, task_id: int, worker_id: str, lease_epoch: int) -> dict[str, Any]:
    task = task_runtime_client.get_task(task_id)
    if (
        task is None
        or task.get("status") != "running"
        or task.get("worker_id") != worker_id
        or task.get("lease_epoch") != lease_epoch
    ):
        raise ProgrammingTaskInterrupted("Programming task no longer owns the active Task Runtime lease.")
    return task


def handle_programming_task(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    *,
    task_id: int,
    worker_id: str,
    lease_epoch: int,
) -> dict[str, Any]:
    """Run Programming assistance without a Host TaskContext or injected services."""
    del checkpoint
    assert_task_owner(task_id=task_id, worker_id=worker_id, lease_epoch=lease_epoch)

    def save_phase(value: dict[str, Any]) -> dict[str, Any]:
        saved = task_runtime_client.save_checkpoint(
            task_id,
            worker_id,
            lease_epoch,
            value,
        )
        if saved.get("status") in {"paused", "cancelled"}:
            raise ProgrammingTaskInterrupted(f"Programming task {saved['status']} at checkpoint.")
        return saved

    save_phase({"phase": "programming_assist_started"})
    try:
        result = execute_assistance(payload)
    except ProgrammingLLMRuntimeError as exc:
        save_phase({
            "phase": "programming_assist_provider_unavailable",
            "retryable": exc.retryable,
        })
        raise
    except (ValueError, TypeError, KeyError) as exc:
        save_phase({"phase": "programming_assist_rejected"})
        raise
    save_phase({
        "phase": "programming_assist_completed",
        "run_record_id": result.get("run_record_id"),
    })
    return result


__all__ = [
    "ProgrammingTaskInterrupted",
    "assert_task_owner",
    "handle_programming_task",
]
