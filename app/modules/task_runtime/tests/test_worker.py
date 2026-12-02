from __future__ import annotations

from app.modules.task_runtime.migrations import initialize_store
from app.modules.task_runtime.manager import create_task, get_task
from app.modules.task_runtime.worker import TaskWorker


def test_portable_worker_executes_injected_handler_without_host(tmp_path, monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "worker.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "worker.lock"))
    initialize_store()
    task = create_task("portable.echo", {"message": "isolated"})

    def handle(payload, checkpoint, context):
        with context.mutation_guard(
            expected_task_type="portable.echo", expected_payload=payload
        ) as assert_current:
            assert assert_current()["status"] == "running"
        return {"message": payload["message"], "assertion": context.assert_current() is None}

    worker = TaskWorker(
        "portable-worker",
        {"portable.echo": handle},
        lease_seconds=30,
    )
    assert worker.run_once() is True
    completed = get_task(task["id"])
    assert completed["status"] == "succeeded"
    assert completed["result"] == {"message": "isolated", "assertion": True}


def test_worker_injects_its_queue_api_into_task_context(tmp_path, monkeypatch):
    from app.modules.task_runtime import manager as task_manager

    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "injected-worker.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "injected-worker.lock"))
    initialize_store()

    class QueueProxy:
        def __getattr__(self, name):
            return getattr(task_manager, name)

    queue_api = QueueProxy()
    task = task_manager.create_task("portable.queue-proxy", {"value": 7})
    observed = []

    def handle(payload, _checkpoint, context):
        observed.append(context._queue_api() is queue_api)
        return {"value": payload["value"]}

    worker = TaskWorker("portable-worker-proxy", {"portable.queue-proxy": handle}, queue_api=queue_api)
    assert worker.run_once() is True
    assert observed == [True]
    assert task_manager.get_task(task["id"])["status"] == "succeeded"
