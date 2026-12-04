"""Host composition adapter for portable, resumable Research plan execution."""
from __future__ import annotations
from typing import Any
from .... import chat_research, ollama
from ....task_worker import TaskContext, TaskInterrupted
from ....modules.research import planner as _planner
from ....modules.research import plan_task as _plan_task
from ....modules.research import repository as _research_repository

RESEARCH_PLAN_TASK_TYPE = "research.plan"
_MAX_ANSWER_CHARS = 12000
validate_plan_payload = _planner.validate_plan_payload
validate_plan = _planner.validate_plan
_parse_plan_response = _planner.parse_plan_response

def build_plan(goal: str, *, max_steps: int = 4) -> list[dict[str, str]]:
    return _planner.build_plan(goal, chat=ollama.chat, max_steps=max_steps)

def _valid_checkpoint(value: Any, max_steps: int):
    return _plan_task._valid_checkpoint(value, max_steps)

def handle_research_plan_task(payload: dict[str, Any], checkpoint: dict[str, Any] | None,
                              context: TaskContext) -> dict[str, Any]:
    try:
        return _plan_task.run_research_plan_task(payload, checkpoint, context,
            build_plan=build_plan, answer=chat_research.answer,
            interruption_exceptions=(TaskInterrupted,), record_run=_research_repository.record_run)
    except _plan_task.ResearchPlanValidationError as exc:
        from ....task_worker import PermanentTaskError
        raise PermanentTaskError(str(exc)) from exc
