from pathlib import Path

from app.modules.autonomous_engineering.application import status_adapters


def test_native_runner_status_receives_state_directory_provider(monkeypatch, tmp_path):
    provider = lambda: tmp_path
    calls = []
    monkeypatch.setattr(
        status_adapters,
        "native_runner_status",
        lambda state_root_provider: calls.append(state_root_provider()) or {
            "running": True, "process_detected": True, "local_ownership": "verified"
        },
    )
    result = status_adapters.collect_runner_status(
        native_state_enabled=lambda: True,
        execution_state_directory=provider,
        process_iter=lambda *_args: (),
    )
    assert calls == [tmp_path]
    assert result["local_ownership"] == "verified"


def test_runner_status_uses_module_process_probe_without_native_state(monkeypatch):
    calls = []
    monkeypatch.setattr(
        status_adapters.ollama_status,
        "runner_status",
        lambda process_iter: calls.append(process_iter) or {"running": False, "process_detected": False},
    )
    process_iter = lambda *_args: ()
    result = status_adapters.collect_runner_status(
        native_state_enabled=lambda: False,
        execution_state_directory=lambda: Path("."),
        process_iter=process_iter,
    )
    assert calls == [process_iter]
    assert result == {"running": False, "process_detected": False}


def test_storage_and_pending_status_are_composed_by_module_adapter():
    result = status_adapters.collect_storage_pending_status(
        storage_accessible=lambda: True,
        pending_work_status=lambda: {"count": 2, "available": True},
    )
    assert result == {"accessible": True, "pending_work": {"count": 2, "available": True}}


def test_module_router_adapter_accepts_host_authentication_as_an_injected_port():
    from app.modules.autonomous_engineering.api import host_adapter

    router = host_adapter.configure_router(lambda: None)
    assert router.prefix == "/api/autonomous-engineering"
