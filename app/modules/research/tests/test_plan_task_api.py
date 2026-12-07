from __future__ import annotations

import pytest

from research.api import plan_tasks


class Context:
    def __init__(self):
        self.checkpoints = []

    def checkpoint(self, value):
        self.checkpoints.append(value)


def _plan():
    return [
        {
            "question": "Which official docs define the feature?",
            "source_focus": "Official vendor docs",
            "acceptance_criteria": "A primary source URL is identified.",
        },
        {
            "question": "What limitations are documented?",
            "source_focus": "Official references and release notes",
            "acceptance_criteria": "Limits and uncertainty are identified.",
        },
    ]


def test_public_plan_task_uses_research_owned_adapters(monkeypatch):
    recorded = []
    answers = []

    monkeypatch.setattr(plan_tasks, "build_research_plan", lambda goal, max_steps=4: _plan())
    monkeypatch.setattr(
        plan_tasks,
        "answer",
        lambda message, history, checkpoint=None: answers.append(message) or "Source-backed answer",
    )
    monkeypatch.setattr(plan_tasks, "record_run", lambda result: recorded.append(result) or 91)

    result = plan_tasks.run_plan_task(
        {"goal": "Compare SQL features", "max_steps": 3},
        None,
        Context(),
    )

    assert result["status"] == "completed"
    assert result["run_record_id"] == 91
    assert len(answers) == 2
    assert recorded[0]["goal_sha256"] == result["goal_sha256"]


def test_public_plan_task_preserves_external_interruption(monkeypatch):
    class Interrupted(RuntimeError):
        pass

    monkeypatch.setattr(plan_tasks, "build_research_plan", lambda goal, max_steps=4: _plan())

    def interrupt(*_args, **_kwargs):
        raise Interrupted("task cancelled")

    monkeypatch.setattr(plan_tasks, "answer", interrupt)

    with pytest.raises(Interrupted, match="task cancelled"):
        plan_tasks.run_plan_task(
            {"goal": "Compare SQL features", "max_steps": 3},
            None,
            Context(),
            interruption_exceptions=(Interrupted,),
        )
