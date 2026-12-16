from __future__ import annotations

def test_task_runtime_and_research_execute_over_real_versioned_http(monkeypatch, tmp_path):
    import socket
    import threading
    import time
    from pathlib import Path

    import uvicorn

    from app.host.module_registry import discover_task_handlers
    from app.modules.research.application import tasks as research_tasks
    from app.modules.research.api import create_router as create_research_router
    from app.modules.research.infrastructure import task_runtime_client
    from app.modules.task_runtime.api import create_app as create_task_runtime_app
    from app.modules.task_runtime.application.worker import TaskWorker
    from app.modules.task_runtime import get_task

    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "integration.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "integration.lock"))
    monkeypatch.setenv("TASK_RUNTIME_API_TOKEN", "task-runtime-secret")
    monkeypatch.setenv("RESEARCH_API_TOKEN", "research-secret")
    monkeypatch.setenv("RESEARCH_TASK_RUNTIME_ENABLED", "true")

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    sock.listen(128)
    port = sock.getsockname()[1]
    base_url = f"http://127.0.0.1:{port}"
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", base_url)
    monkeypatch.setenv("TASK_RUNTIME_MODULES_BASE_URL", base_url)

    app = create_task_runtime_app()
    app.include_router(create_research_router())

    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="critical")
    )
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 8
        while not server.started and time.monotonic() < deadline:
            if not thread.is_alive():
                raise AssertionError("Uvicorn stopped before startup completed.")
            time.sleep(0.02)
        assert server.started, "Uvicorn did not become ready."

        def answer(_message, _history, *, checkpoint):
            checkpoint({"phase": "http_integration_answer", "source_count": 1})
            return "Research result over HTTP"

        monkeypatch.setattr(research_tasks.research_chat, "answer", answer)
        from app.modules.research.api import routes as research_routes

        captured = {}
        original_get_task = task_runtime_client.get_task
        original_save_checkpoint = task_runtime_client.save_checkpoint
        original_handle_task = research_routes.handle_research_task

        def capture_get_task(task_id):
            value = original_get_task(task_id)
            captured["task"] = value
            return value

        def capture_checkpoint(task_id, worker_id, lease_epoch, value):
            saved = original_save_checkpoint(task_id, worker_id, lease_epoch, value)
            captured.setdefault("checkpoints", []).append(saved)
            return saved

        def capture_handler(payload, **identity):
            captured["identity"] = identity
            return original_handle_task(payload, **identity)

        monkeypatch.setattr(task_runtime_client, "get_task", capture_get_task)
        monkeypatch.setattr(task_runtime_client, "save_checkpoint", capture_checkpoint)
        monkeypatch.setattr(research_routes, "handle_research_task", capture_handler)

        modules_root = Path(__file__).resolve().parents[1] / "app" / "modules"
        endpoints = discover_task_handlers(
            module_names={"research"},
            modules_root=modules_root,
            base_url=base_url,
        )
        task = task_runtime_client.create_managed_task(
            "research.answer",
            {"message": "verify the HTTP boundary", "history": []},
            dedupe_key="research-http-integration",
            max_attempts=2,
        )
        worker = TaskWorker(
            "research-http-integration-worker",
            {"research.answer": endpoints["research.answer"]},
            lease_seconds=30,
        )

        assert worker.run_once() is True
        completed = get_task(task["id"])
        assert completed["status"] == "succeeded", {
            "identity": captured.get("identity"),
            "task_seen_by_research": captured.get("task"),
            "checkpoint_responses": captured.get("checkpoints"),
            "final_task": completed,
        }
        assert completed["result"]["reply"] == "Research result over HTTP"
        assert completed["checkpoint"]["phase"] == "research_task_completed"
    finally:
        server.should_exit = True
        thread.join(timeout=8)
        sock.close()
        assert not thread.is_alive()


def test_task_runtime_and_programming_execute_over_real_versioned_http(monkeypatch, tmp_path):
    import socket
    import threading
    import time
    from pathlib import Path

    import uvicorn

    from app.host.module_registry import discover_task_handlers
    from app.modules.programming.api import create_router as create_programming_router
    from app.modules.programming.application import tasks as programming_tasks
    from app.modules.programming.infrastructure import task_runtime_client
    from app.modules.task_runtime.api import create_app as create_task_runtime_app
    from app.modules.task_runtime.application.worker import TaskWorker
    from app.modules.task_runtime import get_task

    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "programming-integration.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "programming-integration.lock"))
    monkeypatch.setenv("TASK_RUNTIME_API_TOKEN", "task-runtime-secret")
    monkeypatch.setenv("PROGRAMMING_API_TOKEN", "programming-secret")
    monkeypatch.setenv("PROGRAMMING_TASK_RUNTIME_ENABLED", "true")

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    sock.listen(128)
    port = sock.getsockname()[1]
    base_url = f"http://127.0.0.1:{port}"
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", base_url)
    monkeypatch.setenv("TASK_RUNTIME_MODULES_BASE_URL", base_url)

    app = create_task_runtime_app()
    app.include_router(create_programming_router())
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="critical")
    )
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 8
        while not server.started and time.monotonic() < deadline:
            if not thread.is_alive():
                raise AssertionError("Uvicorn stopped before Programming startup completed.")
            time.sleep(0.02)
        assert server.started, "Programming HTTP application did not become ready."

        monkeypatch.setattr(
            programming_tasks,
            "execute_assistance",
            lambda payload: {
                "reply": "Programming result over HTTP",
                "execution_performed": False,
                "instruction_length": len(payload["instruction"]),
            },
        )
        modules_root = Path(__file__).resolve().parents[1] / "app" / "modules"
        endpoints = discover_task_handlers(
            module_names={"programming"},
            modules_root=modules_root,
            base_url=base_url,
        )
        payload = {"instruction": "explain the isolated HTTP boundary", "context": ""}
        task = task_runtime_client.create_managed_task(
            "programming.assist",
            payload,
            dedupe_key="programming-http-integration",
            max_attempts=2,
        )
        worker = TaskWorker(
            "programming-http-integration-worker",
            {"programming.assist": endpoints["programming.assist"]},
            lease_seconds=30,
        )

        assert worker.run_once() is True
        completed = get_task(task["id"])
        assert completed["status"] == "succeeded", completed
        assert completed["result"]["reply"] == "Programming result over HTTP"
        assert completed["checkpoint"]["phase"] == "programming_assist_completed"
    finally:
        server.should_exit = True
        thread.join(timeout=8)
        sock.close()
        assert not thread.is_alive()



def test_explicit_module_api_origin_overrides_stale_module_environment(monkeypatch, tmp_path):
    from app.host.module_registry import discover_task_handlers

    module_dir = tmp_path / "research"
    module_dir.mkdir()
    (module_dir / "module.toml").write_text(
        """
[task_handlers]
enabled_by_default = true
contract = "module-task-execution"
contract_version = 1
endpoint = "/api/research/v1/tasks/execute"
base_url_env = "RESEARCH_API_BASE_URL"
task_types = ["research.answer"]
token_env = "RESEARCH_API_TOKEN"
timeout_ms = 4000
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("RESEARCH_API_BASE_URL", "https://stale-module.example")
    explicit_origin = "http://127.0.0.1:8123"

    endpoints = discover_task_handlers(
        module_names={"research"},
        modules_root=tmp_path,
        base_url=explicit_origin,
    )

    assert endpoints["research.answer"]["url"] == (
        "http://127.0.0.1:8123/api/research/v1/tasks/execute"
    )
    assert __import__("os").environ["RESEARCH_API_BASE_URL"] == explicit_origin
