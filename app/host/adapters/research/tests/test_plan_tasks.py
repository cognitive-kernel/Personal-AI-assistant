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
    module_dir = tmp_path / "research"
    module_dir.mkdir()
    (tmp_path / "chat").mkdir()
    (tmp_path / "task_runtime").mkdir()
    (tmp_path / "chat" / "module.toml").write_text('[module]\nname="chat"\n', encoding="utf-8")
    (tmp_path / "task_runtime" / "module.toml").write_text('[module]\nname="task_runtime"\n', encoding="utf-8")
    (module_dir / "module.toml").write_text(
        """
[optional_dependencies.chat_conversations]
target_module = "chat"
base_url_env = "CHAT_API_BASE_URL"

[optional_dependencies.task_runtime]
base_url_env = "TASK_RUNTIME_API_BASE_URL"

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
    monkeypatch.delenv("CHAT_API_BASE_URL", raising=False)
    handlers = discover_task_handlers(
        modules_root=tmp_path,
        base_url="http://127.0.0.1:8000",
    )

    assert set(handlers) == {"research.answer", "research.plan"}
    assert handlers["research.answer"] == {
        "url": "http://127.0.0.1:8000/api/research/v1/tasks/execute",
        "token_env": "RESEARCH_API_TOKEN",
        "timeout_seconds": 60,
    }
    assert os.environ["TASK_RUNTIME_API_BASE_URL"] == "http://127.0.0.1:8000"
    assert "CHAT_API_BASE_URL" not in os.environ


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

def test_research_task_adapter_delegates_primitive_lease_identity(monkeypatch):
    from app.host.adapters.research import tasks as research_tasks
    from app.task_worker import TaskContext

    captured = {}

    def execute(payload, *, task_id, worker_id, lease_epoch):
        captured.update({
            "payload": payload,
            "task_id": task_id,
            "worker_id": worker_id,
            "lease_epoch": lease_epoch,
        })
        return {"reply": "module-owned result"}

    monkeypatch.setattr(research_tasks, "_handle_module_task", execute)
    context = TaskContext(task_id=202, worker_id="research-worker", lease_epoch=7)
    payload = {"message": "question", "history": []}

    assert research_tasks.handle_research_task(payload, None, context) == {
        "reply": "module-owned result"
    }
    assert captured == {
        "payload": payload,
        "task_id": 202,
        "worker_id": "research-worker",
        "lease_epoch": 7,
    }


def test_research_task_adapter_maps_lost_lease_to_task_interrupted(monkeypatch):
    import pytest
    from app.host.adapters.research import tasks as research_tasks
    from app.modules.research.api import ResearchTaskInterrupted
    from app.task_worker import TaskContext, TaskInterrupted

    def reject(*_args, **_kwargs):
        raise ResearchTaskInterrupted("lease is stale")

    monkeypatch.setattr(research_tasks, "_handle_module_task", reject)
    context = TaskContext(task_id=202, worker_id="research-worker", lease_epoch=7)

    with pytest.raises(TaskInterrupted, match="active Task Runtime lease"):
        research_tasks.handle_research_task({"message": "question", "history": []}, None, context)


def test_research_task_adapter_maps_validation_to_permanent_error(monkeypatch):
    import pytest
    from app.host.adapters.research import tasks as research_tasks
    from app.modules.research.api import ResearchTaskValidationError
    from app.task_worker import PermanentTaskError, TaskContext

    def reject(*_args, **_kwargs):
        raise ResearchTaskValidationError("invalid research payload")

    monkeypatch.setattr(research_tasks, "_handle_module_task", reject)
    context = TaskContext(task_id=202, worker_id="research-worker", lease_epoch=7)

    with pytest.raises(PermanentTaskError, match="invalid research payload"):
        research_tasks.handle_research_task({"message": "question", "history": []}, None, context)


def test_research_task_adapter_rejects_missing_lease_identity():
    import pytest
    from app.host.adapters.research import tasks as research_tasks
    from app.task_worker import PermanentTaskError

    class LegacyContext:
        task_id = 202

    with pytest.raises(PermanentTaskError, match="valid Task Runtime lease identity"):
        research_tasks.handle_research_task({"message": "question", "history": []}, None, LegacyContext())


def test_research_task_adapter_maps_unavailable_dependency_to_retryable(monkeypatch):
    import pytest
    from app.host.adapters.research import tasks as research_tasks
    from app.modules.research.api import TaskRuntimeUnavailable
    from app.task_worker import RetryableTaskError, TaskContext

    def unavailable(*_args, **_kwargs):
        raise TaskRuntimeUnavailable("offline")

    monkeypatch.setattr(research_tasks, "_handle_module_task", unavailable)
    context = TaskContext(task_id=202, worker_id="research-worker", lease_epoch=7)

    with pytest.raises(RetryableTaskError, match="temporarily unavailable"):
        research_tasks.handle_research_task({"message": "question", "history": []}, None, context)

