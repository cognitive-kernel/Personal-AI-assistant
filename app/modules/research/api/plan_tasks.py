"""Public Research plan-task entrypoint with module-owned dependencies."""
from __future__ import annotations

from typing import Any

from ..application import chat as research_chat
from ..application.plan_task import (
    ResearchPlanValidationError,
    _valid_checkpoint,
    run_research_plan_task,
)
from ..domain.planner import (
    build_plan as _build_plan,
    parse_plan_response,
    validate_plan,
    validate_plan_payload,
)
from ..infrastructure import ollama_client
from ..infrastructure.repository import record_run

RESEARCH_PLAN_TASK_TYPE = "research.plan"

# Keep the callable as a module-level seam so Host composition and tests can
# inject the answer adapter without reaching into Research internals.
answer = research_chat.answer


def build_research_plan(goal: str, *, max_steps: int = 4) -> list[dict[str, str]]:
    """Create a plan through Research's own Ollama HTTP client."""
    return _build_plan(goal, chat=ollama_client.chat, max_steps=max_steps)


def validate_plan_checkpoint(value: Any, *, max_steps: int):
    """Validate a resumable plan checkpoint without exposing application internals."""
    return _valid_checkpoint(value, max_steps)


def run_plan_task(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    context: Any,
    *,
    interruption_exceptions: tuple[type[BaseException], ...] = (),
) -> dict[str, Any]:
    """Execute/resume a plan using only Research-owned HTTP and persistence adapters."""
    return run_research_plan_task(
        payload,
        checkpoint,
        context,
        build_plan=lambda goal, max_steps: build_research_plan(goal, max_steps=max_steps),
        answer=answer,
        interruption_exceptions=interruption_exceptions,
        record_run=record_run,
    )


__all__ = [
    "RESEARCH_PLAN_TASK_TYPE",
    "ResearchPlanValidationError",
    "build_research_plan",
    "parse_plan_response",
    "run_plan_task",
    "validate_plan",
    "validate_plan_payload",
    "validate_plan_checkpoint",
]
