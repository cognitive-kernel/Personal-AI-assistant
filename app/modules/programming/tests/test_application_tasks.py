from __future__ import annotations

import pytest

from programming.application import tasks


def test_programming_task_handler_uses_remote_lease_and_checkpoints(monkeypatch):
    captured = {"checkpoints": []}
    monkeypatch.setattr(
        tasks.task_runtime_client,
        "get_task",
        lambda task_id: {
            "id": task_id,
            "status": "running",
            "worker_id": "worker-1",
            "lease_epoch": 4,
        },
    )

    def save_checkpoint(task_id, worker_id, lease_epoch, value):
        captured["checkpoints"].append((task_id, worker_id, lease_epoch, value))
        return {"status": "running"}

    monkeypatch.setattr(tasks.task_runtime_client, "save_checkpoint", save_checkpoint)
    monkeypatch.setattr(
        tasks,
        "execute_assistance",
        lambda payload: {"reply": "suggestion", "execution_performed": False},
    )

    result = tasks.handle_programming_task(
        {"instruction": "explain", "context": ""},
        {"phase": "queued"},
        task_id=31,
        worker_id="worker-1",
        lease_epoch=4,
    )

    assert result["reply"] == "suggestion"
    assert captured["checkpoints"][0][3]["phase"] == "programming_assist_started"
    assert captured["checkpoints"][-1][3]["phase"] == "programming_assist_completed"
    assert all(item[:3] == (31, "worker-1", 4) for item in captured["checkpoints"])


def test_programming_task_handler_rejects_a_stale_lease(monkeypatch):
    monkeypatch.setattr(
        tasks.task_runtime_client,
        "get_task",
        lambda _task_id: {
            "id": 31,
            "status": "running",
            "worker_id": "different-worker",
            "lease_epoch": 5,
        },
    )
    with pytest.raises(tasks.ProgrammingTaskInterrupted):
        tasks.handle_programming_task(
            {"instruction": "explain", "context": ""},
            None,
            task_id=31,
            worker_id="worker-1",
            lease_epoch=4,
        )
