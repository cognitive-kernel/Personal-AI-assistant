from __future__ import annotations

from learning_module.infrastructure import task_runtime_client
from learning_module.infrastructure.task_runtime_adapter import TaskRuntimeAdapter


def test_task_runtime_adapter_uses_versioned_managed_task_client(monkeypatch):
    captured = {}

    def create(task_type, payload, **kwargs):
        captured.update(task_type=task_type, payload=payload, **kwargs)
        return {"id": 91, "task_type": task_type, "payload": payload, "status": "queued"}

    monkeypatch.setattr(task_runtime_client, "create_managed_task", create)
    adapter = TaskRuntimeAdapter()
    result = adapter.create_task(
        "learning.run_job",
        {"job_id": 7},
        priority=4,
        max_attempts=3,
        dedupe_key="learning-job:7",
    )

    assert result["id"] == 91
    assert captured == {
        "task_type": "learning.run_job",
        "payload": {"job_id": 7},
        "priority": 4,
        "max_attempts": 3,
        "dedupe_key": "learning-job:7",
        "task_context": None,
        "expected_task_type": None,
        "expected_payload": None,
    }


def test_task_runtime_adapter_uses_public_task_and_cancellation_endpoints(monkeypatch):
    monkeypatch.setattr(task_runtime_client, "get_task", lambda task_id: {"id": task_id})
    monkeypatch.setattr(task_runtime_client, "get_task_by_dedupe_key", lambda key: {"dedupe_key": key})
    monkeypatch.setattr(task_runtime_client, "request_cancel", lambda task_id: {"id": task_id, "status": "cancel_requested"})
    adapter = TaskRuntimeAdapter()

    assert adapter.get_task(3) == {"id": 3}
    assert adapter.get_task_by_dedupe_key("learning-job:3") == {"dedupe_key": "learning-job:3"}
    assert adapter.request_cancel(3) == {"id": 3, "status": "cancel_requested"}
    assert adapter.TERMINAL_STATUSES == {"cancelled", "succeeded", "failed"}
