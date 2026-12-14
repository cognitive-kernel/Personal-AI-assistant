from __future__ import annotations

import pytest

from app.modules.learning.application import learning_service, task_lifecycle


def test_runtime_configuration_binds_host_ports_and_task_runtime(monkeypatch):
    original_settings = learning_service.get_settings
    original_web_sources = learning_service.web_sources
    original_ollama = learning_service.ollama
    original_enqueue = learning_service._enqueue_learning_job
    original_cancel = learning_service._cancel_learning_job_task
    monkeypatch.setattr(learning_service, "get_settings", original_settings)
    monkeypatch.setattr(learning_service, "web_sources", original_web_sources)
    monkeypatch.setattr(learning_service, "ollama", original_ollama)
    monkeypatch.setattr(learning_service, "_enqueue_learning_job", original_enqueue)
    monkeypatch.setattr(learning_service, "_cancel_learning_job_task", original_cancel)

    settings = lambda: {"configured_by": "host"}
    web_sources = object()
    ollama = object()
    task_runtime = object()
    enqueue_calls = []
    cancel_calls = []

    def enqueue(*args, **kwargs):
        enqueue_calls.append((args, kwargs))
        return {"id": 41, "status": "queued"}

    def cancel(*args, **kwargs):
        cancel_calls.append((args, kwargs))
        return {"id": 41, "status": "cancelled"}

    monkeypatch.setattr(task_lifecycle, "enqueue_learning_task", enqueue)
    monkeypatch.setattr(task_lifecycle, "cancel_learning_job", cancel)

    learning_service.configure_runtime(
        settings_provider=settings,
        web_sources_provider=web_sources,
        ollama_provider=ollama,
        task_runtime=task_runtime,
    )

    assert learning_service.get_settings() == {"configured_by": "host"}
    assert learning_service.web_sources is web_sources
    assert learning_service.ollama is ollama
    assert learning_service._enqueue_learning_job(41, priority=7)["id"] == 41
    assert learning_service._cancel_learning_job_task(41)["status"] == "cancelled"

    assert enqueue_calls[0][0] == (41,)
    assert enqueue_calls[0][1]["priority"] == 7
    assert enqueue_calls[0][1]["task_runtime"] is task_runtime
    assert enqueue_calls[0][1]["learning_connection"] is learning_service.learning_connection
    assert cancel_calls[0][0] == (41,)
    assert cancel_calls[0][1]["task_runtime"] is task_runtime
    assert cancel_calls[0][1]["learning_connection"] is learning_service.learning_connection


def test_runtime_configuration_rejects_missing_settings_provider():
    with pytest.raises(TypeError, match="settings_provider"):
        learning_service.configure_runtime(
            settings_provider=None,
            web_sources_provider=object(),
            ollama_provider=object(),
        )


def test_host_adapter_uses_public_composition_contract():
    import ast
    from pathlib import Path

    adapter = Path(__file__).parents[3] / "host" / "adapters" / "learning" / "service.py"
    if not adapter.is_file():
        pytest.skip("Host adapter is outside the isolated Learning package.")

    tree = ast.parse(adapter.read_text(encoding="utf-8"))

    private_patches = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        for target in targets:
            if (
                isinstance(target, ast.Attribute)
                and isinstance(target.value, ast.Name)
                and target.value.id == "_implementation"
            ):
                private_patches.append(target.attr)

    assert private_patches == []

    imports = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    ]
    assert not any(
        node.module == "app" and any(alias.name == "learning_tasks" for alias in node.names)
        for node in imports
    )
    assert "on_cancel=_on_task_cancelled" in adapter.read_text(encoding="utf-8")


def test_public_task_cancel_callback_validates_and_delegates(monkeypatch):
    from app.modules.learning.api import handle_task_cancelled

    calls = []

    def cancel_job(job_id):
        calls.append(job_id)
        return {"id": job_id}

    monkeypatch.setattr(learning_service, "cancel_job", cancel_job)

    assert handle_task_cancelled(None) is None
    assert handle_task_cancelled({"task_type": "other", "payload": {"job_id": 41}}) is None
    assert handle_task_cancelled({"task_type": "learning.run_job", "payload": {"job_id": True}}) is None
    assert handle_task_cancelled({"task_type": "learning.run_job", "payload": {"job_id": "41"}}) is None
    assert handle_task_cancelled({"task_type": "learning.run_job", "payload": {"job_id": 41}}) == {"id": 41}
    assert calls == [41]


def test_public_task_cancel_callback_uses_explicit_host_runtime(monkeypatch):
    from app.modules.learning.api import handle_task_cancelled
    from app.modules.learning.infrastructure import database

    runtime = object()
    connection_provider = object()
    calls = []

    monkeypatch.setattr(database, "learning_connection", connection_provider)
    monkeypatch.setattr(
        task_lifecycle,
        "cancel_learning_job",
        lambda job_id, **kwargs: calls.append((job_id, kwargs)) or {"id": job_id},
    )

    result = handle_task_cancelled(
        {"task_type": "learning.run_job", "payload": {"job_id": 52}},
        task_runtime=runtime,
    )

    assert result == {"id": 52}
    assert calls == [(52, {
        "task_runtime": runtime,
        "learning_connection": connection_provider,
    })]


def test_task_routes_adapter_uses_explicit_host_ports():
    import ast
    from pathlib import Path

    adapter = Path(__file__).parents[3] / "host" / "adapters" / "task_routes.py"
    if not adapter.is_file():
        pytest.skip("Task Routes Host adapter is outside the isolated Learning package.")

    tree = ast.parse(adapter.read_text(encoding="utf-8"))
    imports = [node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
    assert any(
        node.module == "app" and any(alias.name == "task_manager" for alias in node.names)
        for node in imports
    )
    assert any(
        node.module == "app.modules.learning.api"
        and any(alias.name == "handle_task_cancelled" for alias in node.names)
        for node in imports
    )
    assert not any(
        node.module == "app" and any(alias.name == "learning_tasks" for alias in node.names)
        for node in imports
    )
    assert "task_runtime=_host_task_runtime" in adapter.read_text(encoding="utf-8")
