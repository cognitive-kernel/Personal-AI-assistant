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
        modules_root = Path(__file__).resolve().parents[5] / "app" / "modules"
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
        assert completed["status"] == "succeeded"
        assert completed["result"]["reply"] == "Research result over HTTP"
        assert completed["checkpoint"]["phase"] == "research_task_completed"
    finally:
        server.should_exit = True
        thread.join(timeout=8)
        sock.close()
        assert not thread.is_alive()
