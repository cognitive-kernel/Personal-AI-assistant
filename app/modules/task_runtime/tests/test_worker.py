from __future__ import annotations

import pytest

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


def test_worker_dispatches_to_a_versioned_http_module_endpoint(tmp_path, monkeypatch):
    import json
    from app.modules.task_runtime import worker as worker_module
    from app.modules.task_runtime.worker import HTTPTaskEndpoint

    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "http-worker.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "http-worker.lock"))
    monkeypatch.setenv("RESEARCH_API_TOKEN", "research-secret")
    initialize_store()
    task = create_task("research.answer", {"message": "find source"})

    class Response:
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit=-1):
            return json.dumps({
                "contract_version": 1,
                "result": {"answer": "HTTP result"},
            }).encode("utf-8")

    class Opener:
        def __init__(self): self.request = None
        def open(self, request, timeout):
            self.request = request
            assert timeout == 12.0
            return Response()

    opener = Opener()
    monkeypatch.setattr(worker_module, "build_opener", lambda *_args: opener)
    endpoint = HTTPTaskEndpoint(
        "http://127.0.0.1:8000/api/research/v1/tasks/execute",
        token_env="RESEARCH_API_TOKEN",
        timeout_seconds=12,
    )
    from app.modules.task_runtime import manager as task_manager

    class QueueProxy:
        def __getattr__(self, name):
            return getattr(task_manager, name)

        def claim_next_task(self, worker_id, **kwargs):
            claimed = task_manager.claim_next_task(worker_id, **kwargs)
            if claimed is not None:
                claimed["checkpoint"] = {"phase": "source_fetch", "cursor": 3}
            return claimed

    queue_api = QueueProxy()
    worker = TaskWorker(
        "http-module-worker",
        {"research.answer": endpoint},
        queue_api=queue_api,
    )
    assert worker.run_once() is True

    completed = get_task(task["id"])
    assert completed["status"] == "succeeded"
    assert completed["result"] == {"answer": "HTTP result"}
    assert opener.request.full_url == endpoint.url
    assert opener.request.get_header("X-contract-version") == "1"
    assert opener.request.get_header("Authorization") == "Bearer research-secret"
    body = json.loads(opener.request.data.decode("utf-8"))
    assert body["contract_version"] == 1
    assert body["task_type"] == "research.answer"
    assert body["task_id"] == task["id"]
    assert body["worker_id"] == worker.worker_id
    assert body["payload"] == {"message": "find source"}
    assert body["checkpoint"] == {"phase": "source_fetch", "cursor": 3}
    assert body["lease_epoch"] == completed["lease_epoch"]


def test_http_task_endpoint_requires_https_for_non_loopback_hosts():
    from app.modules.task_runtime.worker import HTTPTaskEndpoint

    with pytest.raises(ValueError, match="must use HTTPS"):
        HTTPTaskEndpoint("http://module.example/api/tasks/execute")


def test_worker_retries_when_an_external_module_endpoint_is_unavailable(tmp_path, monkeypatch):
    from urllib.error import URLError
    from app.modules.task_runtime import worker as worker_module
    from app.modules.task_runtime.worker import HTTPTaskEndpoint

    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "http-retry.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "http-retry.lock"))
    initialize_store()
    task = create_task("research.answer", {"message": "retry me"}, max_attempts=3)

    class Opener:
        def open(self, *_args, **_kwargs):
            raise URLError("connection refused")

    monkeypatch.setattr(worker_module, "build_opener", lambda *_args: Opener())
    worker = TaskWorker(
        "http-retry-worker",
        {"research.answer": HTTPTaskEndpoint("http://127.0.0.1:8000/api/research/v1/tasks/execute")},
    )
    assert worker.run_once() is True
    retried = get_task(task["id"])
    assert retried["status"] == "queued"
    assert retried["attempts"] == 1



@pytest.mark.parametrize(
    ("status_code", "expected_status"),
    [
        (404, "queued"),
        (429, "queued"),
        (503, "queued"),
        (400, "failed"),
    ],
)
def test_worker_maps_module_http_status_to_retry_policy(
    tmp_path, monkeypatch, status_code, expected_status
):
    import io
    from urllib.error import HTTPError
    from app.modules.task_runtime import worker as worker_module
    from app.modules.task_runtime.worker import HTTPTaskEndpoint

    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / f"http-{status_code}.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / f"http-{status_code}.lock"))
    initialize_store()
    task = create_task(
        "research.answer",
        {"message": "status mapping"},
        max_attempts=3,
    )
    endpoint = HTTPTaskEndpoint(
        "http://127.0.0.1:8000/api/research/v1/tasks/execute"
    )

    class Opener:
        def open(self, *_args, **_kwargs):
            raise HTTPError(
                endpoint.url,
                status_code,
                "module response",
                {},
                io.BytesIO(b'{"detail":"module response"}'),
            )

    monkeypatch.setattr(worker_module, "build_opener", lambda *_args: Opener())
    worker = TaskWorker("http-status-worker", {"research.answer": endpoint})

    assert worker.run_once() is True
    settled = get_task(task["id"])
    assert settled["status"] == expected_status
    assert settled["attempts"] == 1


@pytest.mark.parametrize(
    "response_body",
    [
        b"not-json",
        b'{"contract_version":2,"result":{}}',
        b'{"contract_version":1,"result":[]}',
    ],
)
def test_worker_fails_closed_on_invalid_module_result_envelope(
    tmp_path, monkeypatch, response_body
):
    from app.modules.task_runtime import worker as worker_module
    from app.modules.task_runtime.worker import HTTPTaskEndpoint

    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "http-invalid.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "http-invalid.lock"))
    initialize_store()
    task = create_task(
        "research.answer",
        {"message": "invalid envelope"},
        max_attempts=3,
    )
    endpoint = HTTPTaskEndpoint(
        "http://127.0.0.1:8000/api/research/v1/tasks/execute"
    )

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit=-1):
            return response_body

    class Opener:
        def open(self, *_args, **_kwargs):
            return Response()

    monkeypatch.setattr(worker_module, "build_opener", lambda *_args: Opener())
    worker = TaskWorker("http-invalid-worker", {"research.answer": endpoint})

    assert worker.run_once() is True
    settled = get_task(task["id"])
    assert settled["status"] == "failed"
    assert settled["attempts"] == 1
