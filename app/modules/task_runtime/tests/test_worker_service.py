from __future__ import annotations

import pytest

from task_runtime.api import start_workers, stop_workers, workers_running


def test_worker_service_uses_only_http_endpoint_specs_and_owns_lifecycle(tmp_path, monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "tasks.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "tasks.lock"))
    stop_workers()

    start_workers(
        {
            "sample.echo": {
                "url": "http://127.0.0.1:9/api/sample/v1/execute",
                "timeout_seconds": 1.0,
            }
        },
        worker_count=1,
        worker_prefix="sample-worker",
    )
    assert workers_running() is True
    assert stop_workers(timeout=3.0) is True
    assert workers_running() is False


def test_worker_service_rejects_in_process_callable_handlers():
    with pytest.raises(ValueError, match="external HTTP endpoint"):
        start_workers({"sample.echo": lambda *_args: {"ok": True}})
