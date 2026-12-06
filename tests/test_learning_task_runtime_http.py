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


def test_learning_task_runtime_asgi_bridge_overrides_configured_network_url(monkeypatch, tmp_path):
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "task-runtime-configured.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "task-runtime-configured.lock"))
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "http://127.0.0.1:8000")
    assert callable(task_runtime_client._HTTP_TRANSPORT)
    assert task_runtime_client._origin() == "http://127.0.0.1:8000"

    with TestClient(app, client=("127.0.0.1", 12345)):
        result = task_runtime_client.create_managed_task(
            "learning.review_candidate",
            {"candidate_id": 41, "query": "Python candidate review", "web_mode": "disabled"},
            dedupe_key="learning-candidate-review:41:" + "a" * 64 + ":request-41",
            max_attempts=2,
        )

    assert isinstance(result, dict), result
    assert isinstance(result.get("id"), int), result
    assert result["task_type"] == "learning.review_candidate"
    assert result["payload"] == {
        "candidate_id": 41,
        "query": "Python candidate review",
        "web_mode": "disabled",
    }
    assert result["status"] == "queued"
