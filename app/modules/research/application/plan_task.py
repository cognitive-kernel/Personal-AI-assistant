"""Portable, bounded and resumable multi-step research-plan execution."""
from __future__ import annotations
import hashlib
from typing import Any, Callable
from ..domain import planner

_MAX_ANSWER_CHARS = 12_000

class ResearchPlanValidationError(ValueError):
    """Raised when a research-plan task payload or checkpoint is invalid."""

def _valid_checkpoint(value: Any, max_steps: int):
    if not isinstance(value, dict):
        return None
    try:
        plan = planner.validate_plan({"steps": value["plan"]}, max_steps=max_steps)
        completed, next_index = value["completed_results"], value["next_step_index"]
        if not isinstance(completed, list) or isinstance(next_index, bool) or not isinstance(next_index, int):
            return None
        if not 0 <= next_index <= len(plan) or len(completed) != next_index:
            return None
        normalized = []
        for index, item in enumerate(completed):
            if (not isinstance(item, dict) or set(item) != {"step_index", "question", "answer"}
                or item["step_index"] != index or item["question"] != plan[index]["question"]
                or not isinstance(item["answer"], str) or len(item["answer"]) > _MAX_ANSWER_CHARS):
                return None
            normalized.append(item)
        return plan, normalized, next_index
    except (KeyError, TypeError, ValueError):
        return None

def run_research_plan_task(
    payload: dict[str, Any], checkpoint: dict[str, Any] | None, context: Any, *,
    build_plan: Callable[..., list[dict[str, str]]], answer: Callable[..., str],
    interruption_exceptions: tuple[type[BaseException], ...] = (),
    record_run: Callable[[dict[str, Any]], int] | None = None,
) -> dict[str, Any]:
    """Run/resume a plan using injected model, research and checkpoint ports."""
    try:
        goal, max_steps = planner.validate_plan_payload(payload)
    except (ValueError, TypeError) as exc:
        raise ResearchPlanValidationError(str(exc)) from exc
    goal_hash = hashlib.sha256(goal.encode("utf-8")).hexdigest()
    resumed = _valid_checkpoint(checkpoint, max_steps)
    if resumed is not None and checkpoint.get("goal_sha256") == goal_hash:
        plan, results, next_index = resumed
    else:
        try:
            plan = planner.validate_plan({"steps": build_plan(goal, max_steps=max_steps)}, max_steps=max_steps)
        except (ValueError, RuntimeError, TypeError) as exc:
            raise ResearchPlanValidationError("Research plan could not be validated: " + str(exc)[:250]) from exc
        results, next_index = [], 0
        context.checkpoint({"phase":"plan_created","goal_sha256":goal_hash,"plan":plan,
            "completed_results":results,"next_step_index":next_index,"total_steps":len(plan)})
    for index in range(next_index, len(plan)):
        step = plan[index]
        context.checkpoint({"phase":"step_started","goal_sha256":goal_hash,"plan":plan,
            "completed_results":results,"next_step_index":index,"total_steps":len(plan),
            "current_question":step["question"]})
        message = (f"Research goal: {goal}\nQuestion {index+1}/{len(plan)}: {step['question']}\n"
            f"Source focus: {step['source_focus']}\nAcceptance criteria: {step['acceptance_criteria']}\n"
            "Answer only this research question, prioritize traceable primary sources, cite exact URLs, "
            "and explicitly state uncertainty or missing evidence.")
        def save_phase(state: dict[str, Any]) -> None:
            context.checkpoint({"phase":str(state.get("phase","research_step")),
                "goal_sha256":goal_hash,"plan":plan,"completed_results":results,
                "next_step_index":index,"total_steps":len(plan),
                **{key:state[key] for key in ("source_count","review_passed") if key in state}})
        try:
            response = answer(message, [], checkpoint=save_phase)
        except BaseException as exc:
            if interruption_exceptions and isinstance(exc, interruption_exceptions):
                raise
            if not isinstance(exc, Exception):
                raise
            raise RuntimeError(f"Research plan stopped at step {index+1}; resume from the saved checkpoint "
                f"after resolving {type(exc).__name__}.") from exc
        if not isinstance(response, str) or not response.strip():
            raise RuntimeError(f"Research step {index+1} returned an empty answer.")
        results.append({"step_index":index,"question":step["question"],"answer":response[:_MAX_ANSWER_CHARS]})
        next_index = index + 1
        context.checkpoint({"phase":"step_completed","goal_sha256":goal_hash,"plan":plan,
            "completed_results":results,"next_step_index":next_index,"total_steps":len(plan)})
    result = {"goal_sha256":goal_hash,"plan":plan,"results":results,
        "completed_steps":len(results),"total_steps":len(plan),"status":"completed"}
    if record_run is not None:
        try:
            result["run_record_id"] = record_run(result)
            result["run_persistence"] = "saved"
        except Exception as exc:
            result["run_persistence"] = "unavailable"
            result["run_persistence_error"] = type(exc).__name__
    return result
