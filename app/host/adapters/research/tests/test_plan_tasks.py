from __future__ import annotations

import os
import pytest

from app.host.adapters.research import plan_tasks
from app.task_worker import PermanentTaskError, TaskInterrupted


def test_host_handler_delegates_to_public_research_contract(monkeypatch):
    context = object()
    captured = {}

    def execute(payload, checkpoint, supplied_context, *, interruption_exceptions):
        captured.update({
            "payload": payload,
            "checkpoint": checkpoint,
            "context": supplied_context,
            "interruptions": interruption_exceptions,
        })
        return {"status": "completed"}

    monkeypatch.setattr(plan_tasks, "run_plan_task", execute)
    payload = {"goal": "Compare SQL features", "max_steps": 3}
    checkpoint = {"next_step_index": 1}

    result = plan_tasks.handle_research_plan_task(payload, checkpoint, context)

    assert result == {"status": "completed"}
    assert captured == {
        "payload": payload,
        "checkpoint": checkpoint,
        "context": context,
        "interruptions": (TaskInterrupted,),
    }


def test_host_handler_maps_module_validation_error_to_permanent_task_error(monkeypatch):
    def reject(*_args, **_kwargs):
        raise plan_tasks.ResearchPlanValidationError("invalid research plan")

    monkeypatch.setattr(plan_tasks, "run_plan_task", reject)

    with pytest.raises(PermanentTaskError, match="invalid research plan"):
        plan_tasks.handle_research_plan_task(
            {"goal": "invalid", "max_steps": 1},
            None,
            object(),
        )


def test_host_registry_discovers_module_task_handlers_without_importing_modules(tmp_path, monkeypatch):
    from app.host.module_registry import discover_task_handlers
    from app.modules.task_runtime import HTTPTaskEndpoint

    module_dir = tmp_path / "research"
    module_dir.mkdir()
    (module_dir / "module.toml").write_text(
        """
[task_handlers]
contract = "module-task-execution"
contract_version = 1
endpoint = "/api/research/v1/tasks/execute"
task_types = ["research.answer", "research.plan"]
token_env = "RESEARCH_API_TOKEN"
timeout_ms = 60000
""",
        encoding="utf-8",
    )
    monkeypatch.delenv("TASK_RUNTIME_API_BASE_URL", raising=False)
    handlers = discover_task_handlers(
        modules_root=tmp_path,
        base_url="http://127.0.0.1:8000",
    )

    assert set(handlers) == {"research.answer", "research.plan"}
    assert handlers["research.answer"] == HTTPTaskEndpoint(
        "http://127.0.0.1:8000/api/research/v1/tasks/execute",
        token_env="RESEARCH_API_TOKEN",
        timeout_seconds=60,
    )
    assert os.environ["TASK_RUNTIME_API_BASE_URL"] == "http://127.0.0.1:8000"


def test_host_registry_rejects_duplicate_task_type_ownership(tmp_path, monkeypatch):
    from app.host.module_registry import ModuleRegistryError, discover_task_handlers

    monkeypatch.delenv("TASK_RUNTIME_API_BASE_URL", raising=False)
    for module_name in ("research", "learning"):
        module_dir = tmp_path / module_name
        module_dir.mkdir()
        (module_dir / "module.toml").write_text(
            '[task_handlers]\ncontract="module-task-execution"\ncontract_version=1\nendpoint="/api/tasks/execute"\ntask_types=["shared.task"]\n',
            encoding="utf-8",
        )
    with pytest.raises(ModuleRegistryError, match="more than one module"):
        discover_task_handlers(modules_root=tmp_path, base_url="http://127.0.0.1:8000")


def test_task_runtime_and_research_execute_over_real_versioned_http(monkeypatch, tmp_path):
    import socket
    import threading
    import time
    from pathlib import Path

    import uvicorn

    from app.host.module_registry import discover_task_handlers
    from app.modules.research.application import tasks as research_tasks
    from app.modules.task_runtime.api import create_app as create_task_runtime_app
    from app.modules.task_runtime.application.worker import TaskWorker
    from app.modules.task_runtime import get_task
    from app.modules.task_runtime.infrastructure import manager as task_manager
    from app.modules.task_runtime.infrastructure import task_runtime_client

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
    app.include_router(__import__(
        "app.modules.research.api.routes",
        fromlist=["create_router"],
    ).create_router())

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
