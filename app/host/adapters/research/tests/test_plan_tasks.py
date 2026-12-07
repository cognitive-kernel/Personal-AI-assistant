from __future__ import annotations

import pytest

from app.host.adapters.research import plan_tasks
from app.task_worker import PermanentTaskError, TaskInterrupted


def test_host_handler_delegates_to_public_research_contract(monkeypatch):
    context = object()
    captured = {}

    def execute(payload, checkpoint, supplied_context, *, interruption_exceptions):
        captured.update({
            "payload": payload,
            "checkpoint": checkpoint,
            "context": supplied_context,
            "interruptions": interruption_exceptions,
        })
        return {"status": "completed"}

    monkeypatch.setattr(plan_tasks, "run_plan_task", execute)
    payload = {"goal": "Compare SQL features", "max_steps": 3}
    checkpoint = {"next_step_index": 1}

    result = plan_tasks.handle_research_plan_task(payload, checkpoint, context)

    assert result == {"status": "completed"}
    assert captured == {
        "payload": payload,
        "checkpoint": checkpoint,
        "context": context,
        "interruptions": (TaskInterrupted,),
    }


def test_host_handler_maps_module_validation_error_to_permanent_task_error(monkeypatch):
    def reject(*_args, **_kwargs):
        raise plan_tasks.ResearchPlanValidationError("invalid research plan")

    monkeypatch.setattr(plan_tasks, "run_plan_task", reject)

    with pytest.raises(PermanentTaskError, match="invalid research plan"):
        plan_tasks.handle_research_plan_task(
            {"goal": "invalid", "max_steps": 1},
            None,
            object(),
        )
