from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.modules.learning.infrastructure import task_runtime_client


def test_learning_task_runtime_asgi_bridge_returns_managed_task(monkeypatch, tmp_path):
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "task-runtime.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "task-runtime.lock"))
    monkeypatch.delenv("TASK_RUNTIME_API_BASE_URL", raising=False)
    assert callable(task_runtime_client._HTTP_TRANSPORT)
    assert task_runtime_client._origin() is None

    with TestClient(app, client=("127.0.0.1", 12345)):
        result = task_runtime_client.create_managed_task(
            "learning.run_job",
            {"job_id": 41},
            dedupe_key="learning-job:41",
            max_attempts=3,
        )

    assert isinstance(result, dict), result
    assert isinstance(result.get("id"), int), result
    assert result["task_type"] == "learning.run_job"
    assert result["payload"] == {"job_id": 41}
    assert result["status"] == "queued"



def test_learning_task_runtime_prefers_explicit_network_endpoint_over_asgi_bridge(monkeypatch):
    from urllib.request import Request

    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "http://127.0.0.1:8000")
    assert task_runtime_client._origin() == "http://127.0.0.1:8000"
    monkeypatch.setattr(
        task_runtime_client,
        "_HTTP_TRANSPORT",
        lambda *_args: (_ for _ in ()).throw(AssertionError("ASGI bridge must not override explicit network URL")),
    )
    captured = {}

    class Response:
        def read(self, _limit=-1):
            return b'{"transport":"network"}'

    class Opener:
        def open(self, request, timeout):
            captured["url"] = request.full_url
            captured["timeout"] = timeout
            return Response()

    monkeypatch.setattr(task_runtime_client, "build_opener", lambda *_args: Opener())
    response = task_runtime_client._open_request(
        Request("http://127.0.0.1:8000/api/tasks"), 3.0
    )

    assert response.read() == b'{"transport":"network"}'
    assert captured == {"url": "http://127.0.0.1:8000/api/tasks", "timeout": 3.0}
