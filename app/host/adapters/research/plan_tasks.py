"""Host task-runner composition for the public Research plan-task contract."""
from __future__ import annotations

from typing import Any

from .... import chat_research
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
from ....modules.research.domain import planner as _research_planner
from ....modules.research.infrastructure import ollama_client as _research_ollama
from ....task_worker import PermanentTaskError, TaskInterrupted

RESEARCH_PLAN_TASK_TYPE = _RESEARCH_PLAN_TASK_TYPE
_MAX_ANSWER_CHARS = 12000


def build_plan(goal: str, *, max_steps: int = 4) -> list[dict[str, str]]:
    """Compatibility entrypoint backed by the Research-owned HTTP client."""
    return _research_planner.build_plan(
        goal, chat=_research_ollama.chat, max_steps=max_steps
    )


def _answer_with_host_chat(
    question: str,
    history: list[dict[str, str]] | None = None,
    *,
    checkpoint=None,
):
    """Preserve the public Research chat contract, including checkpoint callbacks."""
    return chat_research.answer(question, history, checkpoint=checkpoint)


_plan_api.build_research_plan = lambda goal, max_steps: build_plan(goal, max_steps=max_steps)
_plan_api.answer = _answer_with_host_chat


def _valid_checkpoint(value: Any, max_steps: int):
    """Compatibility entrypoint backed by the public Research contract."""
    return validate_plan_checkpoint(value, max_steps=max_steps)


def _parse_plan_response(response: str, *, max_steps: int) -> list[dict[str, str]]:
    return parse_plan_response(response, max_steps=max_steps)


def handle_research_plan_task(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    context: Any,
) -> dict[str, Any]:
    """Run a Research-owned plan while preserving Host task cancellation semantics."""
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
