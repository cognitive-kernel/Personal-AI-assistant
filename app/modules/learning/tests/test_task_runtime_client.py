from __future__ import annotations

import json

from learning_module.infrastructure import task_runtime_client as client


class _Response:
    def __init__(self, value):
        self.raw = json.dumps(value).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, limit):
        return self.raw[:limit]


class _Opener:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        return _Response(self.responses.pop(0))


def test_managed_task_dispatch_uses_versioned_http_contract(monkeypatch):
    monkeypatch.setattr(client, "_origin", lambda: "http://127.0.0.1:8080")
    monkeypatch.setenv("TASK_RUNTIME_API_TOKEN", "test-token")
    opener = _Opener([{
        "id": 17, "task_type": "learning.run_job",
        "payload": {"job_id": 9}, "status": "queued",
    }])
    monkeypatch.setattr(client, "build_opener", lambda *_args: opener)

    result = client.create_managed_task(
        "learning.run_job", {"job_id": 9}, dedupe_key="learning-job:9",
        max_attempts=3,
    )

    assert result["id"] == 17
    request, timeout = opener.requests[0]
    assert request.full_url == "http://127.0.0.1:8080/api/tasks/v1/managed"
    assert request.get_method() == "POST"
    assert request.get_header("X-contract-version") == "1"
    assert request.get_header("Authorization") == "Bearer test-token"
    assert timeout == client._TIMEOUT_SECONDS
    body = json.loads(request.data.decode("utf-8"))
    assert body == {
        "contract_version": 1, "task_type": "learning.run_job",
        "payload": {"job_id": 9}, "dedupe_key": "learning-job:9",
        "priority": 0, "max_attempts": 3, "expected_task_type": None,
        "expected_payload": None, "parent_context": None,
    }


def test_managed_task_dispatch_degrades_when_task_runtime_is_disabled(monkeypatch):
    monkeypatch.setattr(client, "_origin", lambda: None)
    assert client.create_managed_task(
        "learning.run_job", {"job_id": 9}, dedupe_key="learning-job:9"
    ) is None


def test_learning_job_cancellation_targets_active_recovery_task(monkeypatch):
    monkeypatch.setattr(client, "_origin", lambda: "http://127.0.0.1:8080")
    opener = _Opener([
        {"id": 17, "status": "failed"},
        {"id": 18, "status": "running"},
        {"id": 18, "status": "cancelling"},
    ])
    monkeypatch.setattr(client, "build_opener", lambda *_args: opener)

    result = client.cancel_learning_task(9)

    assert result["id"] == 18
    assert [request.get_method() for request, _timeout in opener.requests] == ["GET", "GET", "POST"]
    assert opener.requests[-1][0].full_url == "http://127.0.0.1:8080/api/tasks/v1/18/cancel"



def test_learning_service_keeps_job_queued_when_task_runtime_is_unavailable(monkeypatch):
    from learning_module.application import learning_service

    monkeypatch.setattr(
        learning_service.task_runtime_client,
        "create_managed_task",
        lambda *_args, **_kwargs: None,
    )

    result = learning_service._enqueue_learning_job(9)

    assert result == {"id": None, "status": "unavailable"}


def test_task_lookup_uses_versioned_dedupe_key_endpoint(monkeypatch):
    monkeypatch.setattr(client, "_origin", lambda: "http://127.0.0.1:8080")
    monkeypatch.setenv("TASK_RUNTIME_API_TOKEN", "test-token")
    opener = _Opener([{"id": 23, "status": "running", "task_type": "learning.run_job", "payload": {"job_id": 9}}])
    monkeypatch.setattr(client, "build_opener", lambda *_args: opener)

    result = client.get_task_by_dedupe_key("learning-job:9")

    assert result["id"] == 23
    request, timeout = opener.requests[0]
    assert request.full_url == "http://127.0.0.1:8080/api/tasks/v1/by-dedupe-key/learning-job%3A9"
    assert request.get_method() == "GET"
    assert request.get_header("X-contract-version") == "1"
    assert request.get_header("Authorization") == "Bearer test-token"
    assert timeout == client._TIMEOUT_SECONDS


def test_task_lookup_by_id_uses_public_task_resource_endpoint(monkeypatch):
    monkeypatch.setattr(client, "_origin", lambda: "http://127.0.0.1:8080")
    opener = _Opener([{"id": 23, "status": "running"}])
    monkeypatch.setattr(client, "build_opener", lambda *_args: opener)

    result = client.get_task(23)

    assert result["id"] == 23
    assert opener.requests[0][0].full_url == "http://127.0.0.1:8080/api/tasks/23"
    assert client.get_task(True) is None



def test_task_control_uses_versioned_public_resource_endpoints(monkeypatch):
    monkeypatch.setattr(client, "_origin", lambda: "http://127.0.0.1:8080")
    opener = _Opener([
        {"id": 31, "status": "cancel_requested"},
        {"id": 31, "status": "pause_requested"},
        {"id": 31, "status": "queued"},
    ])
    monkeypatch.setattr(client, "build_opener", lambda *_args: opener)

    assert client.is_configured() is True
    assert client.cancel_task(31)["status"] == "cancel_requested"
    assert client.pause_task(31)["status"] == "pause_requested"
    assert client.resume_task(31)["status"] == "queued"
    assert [request.full_url for request, _timeout in opener.requests] == [
        "http://127.0.0.1:8080/api/tasks/31/cancel",
        "http://127.0.0.1:8080/api/tasks/31/pause",
        "http://127.0.0.1:8080/api/tasks/31/resume",
    ]


def test_task_runtime_configuration_is_false_without_external_endpoint(monkeypatch):
    monkeypatch.setattr(client, "_origin", lambda: None)
    assert client.is_configured() is False



def test_checkpoint_save_uses_versioned_lease_fenced_http_contract(monkeypatch):
    monkeypatch.setattr(client, "_origin", lambda: "http://127.0.0.1:8080")
    monkeypatch.setenv("TASK_RUNTIME_API_TOKEN", "test-token")
    task = {
        "id": 31,
        "worker_id": "learning-worker-1",
        "lease_epoch": 4,
        "status": "running",
        "checkpoint": {"phase": "case_finished"},
    }
    opener = _Opener([{"contract_version": 1, "task": task}])
    monkeypatch.setattr(client, "build_opener", lambda *_args: opener)

    result = client.save_checkpoint(
        31,
        "learning-worker-1",
        4,
        {"phase": "case_finished"},
    )

    assert result == task
    request, timeout = opener.requests[0]
    assert request.full_url == "http://127.0.0.1:8080/api/tasks/v1/31/checkpoint"
    assert request.get_method() == "POST"
    assert request.get_header("X-contract-version") == "1"
    assert request.get_header("Authorization") == "Bearer test-token"
    assert timeout == client._TIMEOUT_SECONDS
    assert json.loads(request.data.decode("utf-8")) == {
        "contract_version": 1,
        "worker_id": "learning-worker-1",
        "lease_epoch": 4,
        "checkpoint": {"phase": "case_finished"},
    }


def test_checkpoint_save_fails_closed_when_task_runtime_is_disabled(monkeypatch):
    monkeypatch.setattr(client, "_origin", lambda: None)
    import pytest

    with pytest.raises(client.TaskRuntimeUnavailable):
        client.save_checkpoint(
            31,
            "learning-worker-1",
            4,
            {"phase": "case_finished"},
        )
