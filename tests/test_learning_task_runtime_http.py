from __future__ import annotations

import json

from app.modules.learning.infrastructure import task_runtime_client


class _Response:
    def __init__(self, value):
        self.value = json.dumps(value).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, size=-1):
        return self.value[:size]


class _Opener:
    def __init__(self, value):
        self.response = _Response(value)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        return self.response


def test_learning_task_runtime_degrades_when_external_endpoint_is_not_configured(monkeypatch):
    monkeypatch.delenv("TASK_RUNTIME_API_BASE_URL", raising=False)
    assert task_runtime_client._origin() is None
    assert task_runtime_client.is_configured() is False
    assert task_runtime_client.create_managed_task(
        "learning.run_job",
        {"job_id": 41},
        dedupe_key="learning-job:41",
        max_attempts=3,
    ) is None


def test_learning_task_runtime_uses_its_own_versioned_http_client(monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "http://127.0.0.1:8000")
    monkeypatch.setenv("TASK_RUNTIME_API_TOKEN", "learning-task-token")
    opener = _Opener({
        "id": 41,
        "task_type": "learning.run_job",
        "payload": {"job_id": 41},
        "status": "queued",
    })
    monkeypatch.setattr(task_runtime_client, "build_opener", lambda *_args: opener)
    result = task_runtime_client.create_managed_task(
        "learning.run_job",
        {"job_id": 41},
        dedupe_key="learning-job:41",
        max_attempts=3,
    )
    assert result["id"] == 41
    request, timeout = opener.requests[0]
    assert request.full_url == "http://127.0.0.1:8000/api/tasks/v1/managed"
    assert request.get_header("X-contract-version") == "1"
    assert request.get_header("Authorization") == "Bearer learning-task-token"
    assert json.loads(request.data)["dedupe_key"] == "learning-job:41"
    assert timeout == task_runtime_client._TIMEOUT_SECONDS


def test_learning_task_runtime_rejects_non_loopback_http_endpoint(monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "http://task-runtime.example:8000")
    assert task_runtime_client._origin() is None
    assert task_runtime_client.is_configured() is False
