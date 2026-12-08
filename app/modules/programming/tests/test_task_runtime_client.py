from __future__ import annotations

import json

from programming.infrastructure import task_runtime_client


class _Response:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, _limit):
        return json.dumps(self.value).encode("utf-8")


class _Opener:
    def __init__(self, response):
        self.response = response
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        return self.response


def test_programming_task_runtime_client_uses_versioned_create_get_checkpoint_contracts(monkeypatch):
    monkeypatch.setenv("PROGRAMMING_TASK_RUNTIME_ENABLED", "true")
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "http://127.0.0.1:8000")
    monkeypatch.setenv("TASK_RUNTIME_API_TOKEN", "task-secret")

    create = _Opener(_Response({"id": 10, "task_type": "programming.assist", "status": "queued"}))
    monkeypatch.setattr(task_runtime_client.urllib.request, "build_opener", lambda *_args: create)
    task = task_runtime_client.create_managed_task(
        "programming.assist",
        {"instruction": "explain", "context": ""},
        dedupe_key="programming:test",
    )
    assert task["id"] == 10
    request, _timeout = create.requests[0]
    assert request.full_url.endswith("/api/tasks/v1/managed")
    assert request.get_header("X-contract-version") == "1"
    assert request.get_header("Authorization") == "Bearer task-secret"

    get = _Opener(_Response({
        "contract_version": 1,
        "task": {"id": 10, "status": "running", "worker_id": "worker-1", "lease_epoch": 2},
    }))
    monkeypatch.setattr(task_runtime_client.urllib.request, "build_opener", lambda *_args: get)
    assert task_runtime_client.get_task(10)["worker_id"] == "worker-1"

    checkpoint = _Opener(_Response({
        "contract_version": 1,
        "task": {"id": 10, "status": "running", "checkpoint": {"phase": "done"}},
    }))
    monkeypatch.setattr(task_runtime_client.urllib.request, "build_opener", lambda *_args: checkpoint)
    saved = task_runtime_client.save_checkpoint(10, "worker-1", 2, {"phase": "done"})
    assert saved["checkpoint"] == {"phase": "done"}
    assert checkpoint.requests[0][0].full_url.endswith("/api/tasks/v1/10/checkpoint")



def test_programming_task_runtime_client_fails_closed_when_disabled_or_unconfigured(monkeypatch):
    import pytest

    monkeypatch.setenv("PROGRAMMING_TASK_RUNTIME_ENABLED", "0")
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "http://127.0.0.1:8000")
    with pytest.raises(task_runtime_client.TaskRuntimeUnavailable):
        task_runtime_client.create_managed_task(
            "programming.assist", {"instruction": "explain"}, dedupe_key="disabled"
        )
    with pytest.raises(task_runtime_client.TaskRuntimeUnavailable):
        task_runtime_client.get_task(10)
    with pytest.raises(task_runtime_client.TaskRuntimeUnavailable):
        task_runtime_client.save_checkpoint(10, "worker-1", 2, {"phase": "done"})

    monkeypatch.setenv("PROGRAMMING_TASK_RUNTIME_ENABLED", "1")
    monkeypatch.delenv("TASK_RUNTIME_API_BASE_URL")
    with pytest.raises(task_runtime_client.TaskRuntimeUnavailable):
        task_runtime_client.create_managed_task(
            "programming.assist", {"instruction": "explain"}, dedupe_key="unconfigured"
        )


def test_programming_task_runtime_client_maps_unreachable_peer_to_typed_error(monkeypatch):
    import pytest

    monkeypatch.setenv("PROGRAMMING_TASK_RUNTIME_ENABLED", "1")
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "http://127.0.0.1:1")
    with pytest.raises(task_runtime_client.TaskRuntimeUnavailable):
        task_runtime_client.create_managed_task(
            "programming.assist", {"instruction": "explain"}, dedupe_key="unreachable"
        )
    with pytest.raises(task_runtime_client.TaskRuntimeUnavailable):
        task_runtime_client.get_task(10)
    with pytest.raises(task_runtime_client.TaskRuntimeUnavailable):
        task_runtime_client.save_checkpoint(10, "worker-1", 2, {"phase": "done"})
