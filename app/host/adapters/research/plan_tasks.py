"""Host task-runner composition for the public Research plan-task contract."""
from __future__ import annotations

from typing import Any

from ....modules.research.api import plan_tasks as _plan_api
from ....modules.research.api.plan_tasks import (
    RESEARCH_PLAN_TASK_TYPE as _RESEARCH_PLAN_TASK_TYPE,
    ResearchPlanValidationError,
    parse_plan_response,
    run_plan_task,
    validate_plan,
    validate_plan_payload,
    validate_plan_checkpoint,
)
from ....task_worker import PermanentTaskError, TaskInterrupted

RESEARCH_PLAN_TASK_TYPE = _RESEARCH_PLAN_TASK_TYPE


def build_plan(goal: str, *, max_steps: int = 4) -> list[dict[str, str]]:
    """Compatibility entrypoint backed by Research's public module API."""
    return _plan_api.build_research_plan(goal, max_steps=max_steps)


def _valid_checkpoint(value: Any, max_steps: int):
    return validate_plan_checkpoint(value, max_steps=max_steps)


def _parse_plan_response(response: str, *, max_steps: int) -> list[dict[str, str]]:
    return parse_plan_response(response, max_steps=max_steps)


def handle_research_plan_task(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    context: Any,
) -> dict[str, Any]:
    try:
        return run_plan_task(
            payload,
            checkpoint,
            context,
            interruption_exceptions=(TaskInterrupted,),
        )
    except ResearchPlanValidationError as exc:
        raise PermanentTaskError(str(exc)) from exc


__all__ = [
    "RESEARCH_PLAN_TASK_TYPE",
    "build_plan",
    "validate_plan_payload",
    "validate_plan",
    "_parse_plan_response",
    "_valid_checkpoint",
    "handle_research_plan_task",
]
