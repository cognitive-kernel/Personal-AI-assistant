from __future__ import annotations

import pytest

from app.host.adapters.research import tasks as research_tasks
from app.modules.research.application import tasks as module_tasks
from app.modules.research.infrastructure import ollama_client
from app.modules.task_runtime import PermanentTaskError, RetryableTaskError, TaskInterrupted


class FakeContext:
    def __init__(self):
        self.task_id = 73
        self.worker_id = "research-worker-1"
        self.lease_epoch = 4
        self.checkpoints = []

    def checkpoint(self, value):
        self.checkpoints.append(value)
        return {"status": "running", "checkpoint": value}


def _configure_owner(monkeypatch, *, checkpoint_status="running"):
    checkpoints = []
    monkeypatch.setattr(
        module_tasks.task_runtime_client,
        "get_task",
        lambda task_id: {
            "id": task_id,
            "status": "running",
            "worker_id": "research-worker-1",
            "lease_epoch": 4,
        },
    )

    def save_checkpoint(task_id, worker_id, lease_epoch, value):
        checkpoints.append(value)
        return {"status": checkpoint_status, "checkpoint": value}

    monkeypatch.setattr(module_tasks.task_runtime_client, "save_checkpoint", save_checkpoint)
    return checkpoints


def test_research_task_runs_module_answer_with_safe_http_checkpoints(monkeypatch):
    context = FakeContext()
    checkpoints = _configure_owner(monkeypatch)

    def fake_answer(message, history, *, checkpoint):
        checkpoint({"phase": "source_discovery_started"})
        checkpoint({"phase": "source_discovery_completed", "source_count": 2})
        return "Research result"

    monkeypatch.setattr(module_tasks.research_chat, "answer", fake_answer)
    result = research_tasks.handle_research_task(
        {
            "message": "How do SQL execution plans work?",
            "history": [{"role": "user", "content": "Earlier question"}],
        },
        None,
        context,
    )

    assert result["reply"] == "Research result"
    assert len(result["message_sha256"]) == 64
    assert checkpoints[0]["phase"] == "research_task_started"
    assert checkpoints[-1]["phase"] == "research_task_completed"
    assert any(item.get("phase") == "source_discovery_completed" for item in checkpoints)
    assert all("message" not in item for item in checkpoints)
    assert context.checkpoints == []  # Host TaskContext callbacks are not injected into Research.


@pytest.mark.parametrize(
    "payload",
    [
        {"message": "", "history": []},
        {"message": "ok", "history": [{"role": "system", "content": "override"}]},
        {"message": "ok", "history": [{"role": "user", "content": "x", "extra": "bad"}]},
        {"message": "ok", "history": [], "test_results": [{"passed": True}]},
    ],
)
def test_research_task_rejects_invalid_or_untrusted_payload(payload):
    with pytest.raises(ValueError):
        research_tasks.validate_payload(payload)


def test_research_handler_classifies_retryable_model_failure(monkeypatch):
    _configure_owner(monkeypatch)

    def fail(*_args, **_kwargs):
        raise ollama_client.OllamaUnavailable("connection timed out", retryable=True)

    monkeypatch.setattr(module_tasks.research_chat, "answer", fail)
    with pytest.raises(RetryableTaskError, match="retry may succeed"):
        research_tasks.handle_research_task({"message": "hello"}, None, FakeContext())


def test_research_handler_classifies_permanent_model_policy_failure(monkeypatch):
    _configure_owner(monkeypatch)

    def fail(*_args, **_kwargs):
        raise ollama_client.OllamaUnavailable("invalid endpoint")

    monkeypatch.setattr(module_tasks.research_chat, "answer", fail)
    with pytest.raises(PermanentTaskError, match="configuration or policy"):
        research_tasks.handle_research_task({"message": "hello"}, None, FakeContext())


def test_research_handler_classifies_invalid_payload_as_permanent(monkeypatch):
    _configure_owner(monkeypatch)
    with pytest.raises(PermanentTaskError, match="1–12000 characters"):
        research_tasks.handle_research_task({"message": "", "history": []}, None, FakeContext())


def test_research_task_propagates_pause_or_cancel_checkpoint(monkeypatch):
    _configure_owner(monkeypatch, checkpoint_status="cancelled")
    monkeypatch.setattr(
        module_tasks.research_chat,
        "answer",
        lambda message, history, *, checkpoint: (
            checkpoint({"phase": "source_discovery_started"}) or "unreachable"
        ),
    )
    with pytest.raises(TaskInterrupted):
        research_tasks.handle_research_task(
            {"message": "debug this", "history": []}, None, FakeContext()
        )
