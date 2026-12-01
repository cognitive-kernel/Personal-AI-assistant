from __future__ import annotations
import hashlib
import pytest
from research import plan_task

def _plan():
    return [
        {"question":"Which official docs define the feature?","source_focus":"Official vendor docs","acceptance_criteria":"A primary source URL is identified."},
        {"question":"What limitations are documented?","source_focus":"Official references and release notes","acceptance_criteria":"Limits and uncertainty are identified."},
    ]

class Context:
    def __init__(self, checkpoint=None):
        self.checkpoint_data, self.saved = checkpoint, []
    def checkpoint(self, value):
        self.checkpoint_data=value
        self.saved.append(value)

def test_plan_task_checkpoints_each_step():
    context, answers = Context(), []
    result=plan_task.run_research_plan_task({"goal":"Compare SQL features","max_steps":3},None,context,
        build_plan=lambda *_a,**_k:_plan(),
        answer=lambda message,history,checkpoint=None: answers.append(message) or f"Answer {len(answers)}")
    assert result["status"]=="completed" and result["completed_steps"]==2
    assert len(answers)==2 and context.checkpoint_data["next_step_index"]==2

def test_plan_task_resumes_without_repeating_completed_step():
    goal="Compare SQL features"; plan=_plan()
    checkpoint={"goal_sha256":hashlib.sha256(goal.encode()).hexdigest(),"plan":plan,
        "completed_results":[{"step_index":0,"question":plan[0]["question"],"answer":"Prior answer"}],
        "next_step_index":1}
    calls=[]
    result=plan_task.run_research_plan_task({"goal":goal,"max_steps":3},checkpoint,Context(checkpoint),
        build_plan=lambda *_a,**_k:pytest.fail("saved plan should be reused"),
        answer=lambda message,history,checkpoint=None:calls.append(message) or "Second answer")
    assert len(calls)==1 and result["results"][0]["answer"]=="Prior answer"

def test_plan_task_rejects_invalid_payload():
    with pytest.raises(plan_task.ResearchPlanValidationError):
        plan_task.run_research_plan_task({"goal":"invalid"},None,Context(),
            build_plan=lambda *_a,**_k:_plan(),answer=lambda *_a,**_k:"unused")

def test_plan_task_propagates_interruption():
    class Interrupted(Exception): pass
    with pytest.raises(Interrupted):
        plan_task.run_research_plan_task({"goal":"Compare SQL features","max_steps":3},None,Context(),
            build_plan=lambda *_a,**_k:_plan(),
            answer=lambda *_a,**_k:(_ for _ in ()).throw(Interrupted()),
            interruption_exceptions=(Interrupted,))


def test_plan_task_invokes_optional_history_repository():
    recorded = []
    result = plan_task.run_research_plan_task(
        {"goal": "Compare SQL features", "max_steps": 3},
        None,
        Context(),
        build_plan=lambda *_a, **_k: _plan(),
        answer=lambda *_a, **_k: "Source-backed answer",
        record_run=lambda value: recorded.append(value) or 73,
    )
    assert result["run_record_id"] == 73
    assert result["run_persistence"] == "saved"
    assert recorded[0]["goal_sha256"] == result["goal_sha256"]
    assert "results" in recorded[0]


def test_plan_task_reports_history_store_failure_without_failing_research():
    def fail(_value):
        raise RuntimeError("private database location")

    result = plan_task.run_research_plan_task(
        {"goal": "Compare SQL features", "max_steps": 3},
        None,
        Context(),
        build_plan=lambda *_a, **_k: _plan(),
        answer=lambda *_a, **_k: "Source-backed answer",
        record_run=fail,
    )
    assert result["status"] == "completed"
    assert result["run_persistence"] == "unavailable"
    assert result["run_persistence_error"] == "RuntimeError"
    assert "private database location" not in str(result)
