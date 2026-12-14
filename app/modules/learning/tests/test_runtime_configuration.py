from __future__ import annotations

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
    try:
        learning_service.configure_runtime(
            settings_provider=None,
            web_sources_provider=object(),
            ollama_provider=object(),
        )
    except TypeError as exc:
        assert "settings_provider" in str(exc)
    else:
        raise AssertionError("Invalid Host settings port was accepted.")
