from __future__ import annotations

import json
from urllib.request import Request

from fastapi.testclient import TestClient

from app.main import app
from app.modules.learning.infrastructure import task_runtime_client


def test_learning_task_runtime_asgi_bridge_returns_managed_task(monkeypatch, tmp_path):
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "task-runtime.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "task-runtime.lock"))
    assert callable(task_runtime_client._HTTP_TRANSPORT)

    payload = {
        "contract_version": 1,
        "task_type": "learning.run_job",
        "payload": {"job_id": 41},
        "dedupe_key": "learning-job:41",
        "priority": 0,
        "max_attempts": 3,
        "expected_task_type": None,
        "expected_payload": None,
        "parent_context": None,
    }
    request = Request(
        "http://task-runtime.internal/api/tasks/v1/managed",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Contract-Version": "1",
        },
        method="POST",
    )

    with TestClient(app, client=("127.0.0.1", 12345)):
        with task_runtime_client._HTTP_TRANSPORT(request, 4.0) as response:
            result = json.loads(response.read(1024 * 1024).decode("utf-8"))

    assert isinstance(result.get("id"), int)
    assert result["task_type"] == "learning.run_job"
    assert result["payload"] == {"job_id": 41}
    assert result["status"] == "queued"
