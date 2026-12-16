from __future__ import annotations

import pytest

from engineering_module.infrastructure import task_runtime_client as client


def test_create_managed_task_sends_fenced_parent_contract(monkeypatch):
    calls = []

    def request(path, **kwargs):
        calls.append((path, kwargs))
        return {"id": 17, "task_type": "autonomous_engineering.cleanup_batch", "status": "queued"}

    monkeypatch.setattr(client, "_request", request)
    result = client.create_managed_task(
        "autonomous_engineering.cleanup_batch",
        {"snapshot_task_id": 8, "previous_task_id": 9, "batch_index": 1, "start_index": 5, "end_index": 10},
        dedupe_key="autonomous-engineering:cleanup:8:delete:1",
        parent_context={"task_id": 9, "worker_id": "worker-a", "lease_epoch": 3},
        expected_task_type="autonomous_engineering.cleanup_batch",
        expected_payload={"snapshot_task_id": 8, "previous_task_id": 4, "batch_index": 0, "start_index": 0, "end_index": 5},
        max_attempts=3,
    )

    assert result["id"] == 17
    path, kwargs = calls[0]
    assert path == "/api/tasks/v1/managed"
    assert kwargs["method"] == "POST"
    assert kwargs["body"]["parent_context"] == {
        "task_id": 9, "worker_id": "worker-a", "lease_epoch": 3
    }
    assert kwargs["body"]["expected_task_type"] == "autonomous_engineering.cleanup_batch"
    assert kwargs["body"]["expected_payload"]["batch_index"] == 0
    assert kwargs["body"]["dedupe_key"] == "autonomous-engineering:cleanup:8:delete:1"


def test_create_managed_task_rejects_partial_parent_context():
    with pytest.raises(ValueError, match="supplied together"):
        client.create_managed_task(
            "autonomous_engineering.cleanup_snapshot",
            {"root_task_id": 1},
            dedupe_key="autonomous-engineering:cleanup:1:snapshot:0",
            parent_context={"task_id": 1, "worker_id": "worker-a", "lease_epoch": 1},
        )


def test_create_managed_task_rejects_mismatched_response(monkeypatch):
    monkeypatch.setattr(
        client,
        "_request",
        lambda *_args, **_kwargs: {"id": 17, "task_type": "wrong.task"},
    )
    with pytest.raises(client.TaskRuntimeUnavailable, match="invalid managed task"):
        client.create_managed_task(
            "autonomous_engineering.cleanup_runs",
            {"confirm": True},
            dedupe_key="autonomous-engineering:cleanup:request",
        )


def test_save_checkpoint_uses_short_bounded_timeout(monkeypatch):
    calls = []

    def request(path, **kwargs):
        calls.append((path, kwargs))
        return {
            "contract_version": 1,
            "task": {"id": 21, "status": "running", "checkpoint": {"next_index": 1}},
        }

    monkeypatch.setattr(client, "_request", request)
    result = client.save_checkpoint(
        21, "worker-a", 2, {"next_index": 1, "deleted_count": 1, "preserved_count": 0}
    )

    assert result["id"] == 21
    path, kwargs = calls[0]
    assert path == "/api/tasks/v1/checkpoint"
    assert kwargs["timeout"] == client._CHECKPOINT_TIMEOUT_SECONDS
