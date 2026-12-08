"""Research plan execution with module-owned Task Runtime, Ollama and persistence clients."""
from __future__ import annotations

from typing import Any

from .chat import answer
from .plan_task import run_research_plan_task
from .tasks import ResearchTaskInterrupted, assert_task_owner
from ..domain.planner import build_plan
from ..infrastructure import ollama_client, task_runtime_client
from ..infrastructure.repository import record_run


class _TaskRuntimeCheckpointContext:
    def __init__(self, *, task_id: int, worker_id: str, lease_epoch: int) -> None:
        self.task_id = task_id
        self.worker_id = worker_id
        self.lease_epoch = lease_epoch

    def checkpoint(self, value: dict[str, Any]) -> dict[str, Any]:
        saved = task_runtime_client.save_checkpoint(
            self.task_id,
            self.worker_id,
            self.lease_epoch,
            value,
        )
        if saved.get("status") in {"paused", "cancelled"}:
            raise ResearchTaskInterrupted(f"Research plan task {saved['status']} at checkpoint.")
        return saved


def handle_research_plan_task(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    *,
    task_id: int,
    worker_id: str,
    lease_epoch: int,
) -> dict[str, Any]:
    """Run/resume a Research plan without a Host TaskContext or injected callbacks."""
    assert_task_owner(task_id=task_id, worker_id=worker_id, lease_epoch=lease_epoch)
    context = _TaskRuntimeCheckpointContext(
        task_id=task_id,
        worker_id=worker_id,
        lease_epoch=lease_epoch,
    )
    return run_research_plan_task(
        payload,
        checkpoint,
        context,
        build_plan=lambda goal, max_steps: build_plan(
            goal,
            chat=ollama_client.chat,
            max_steps=max_steps,
        ),
        answer=answer,
        interruption_exceptions=(ResearchTaskInterrupted,),
        record_run=record_run,
    )
