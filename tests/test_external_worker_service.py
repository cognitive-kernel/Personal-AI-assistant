from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

import pytest

MODULE_ROOT = Path(__file__).resolve().parents[1] / "app" / "modules"
sys.path.insert(0, str(MODULE_ROOT))
from task_runtime.scripts import external_worker as service


def test_external_service_composes_manifest_http_handlers_into_isolated_lanes(monkeypatch):
    def discover(*, module_names):
        name = next(iter(module_names))
        return {f"{name}.task": {"url": f"http://127.0.0.1:8000/{name}/execute"}}

    monkeypatch.setattr(service, "discover_task_handlers", discover)
    monkeypatch.setenv("CHAT_MAX_CONCURRENT_JOBS", "2")
    monkeypatch.setenv("LEARNING_MAX_CONCURRENT_JOBS", "3")
    monkeypatch.setenv("PROGRAMMING_MAX_CONCURRENT_JOBS", "4")

    lanes = service.build_worker_lanes()

    assert [lane["worker_prefix"] for lane in lanes] == [
        "chat-worker", "learning-worker", "system-worker", "autonomous-engineering-worker", "application-worker"
    ]
    assert [lane["worker_count"] for lane in lanes] == [2, 3, 1, 1, 4]
    assert all(lane["restrict_task_types"] is True for lane in lanes)
    assert all(
        isinstance(handler, dict) and "url" in handler
        for lane in lanes
        for handler in lane["handlers"].values()
    )


@pytest.mark.parametrize("value", ["0", "9", "invalid"])
def test_external_service_rejects_invalid_worker_counts(monkeypatch, value):
    monkeypatch.setenv("CHAT_MAX_CONCURRENT_JOBS", value)
    with pytest.raises(ValueError, match="CHAT_MAX_CONCURRENT_JOBS"):
        service._worker_count("CHAT_MAX_CONCURRENT_JOBS")


def test_external_service_rejects_non_loopback_bind_addresses(monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_SERVICE_HOST", "0.0.0.0")
    monkeypatch.setenv("TASK_RUNTIME_SERVICE_PORT", "8081")
    monkeypatch.setattr(service, "build_worker_lanes", lambda: [])
    monkeypatch.setattr(service, "start_worker_lanes", lambda _lanes: None)
    with pytest.raises(ValueError, match="loopback"):
        service.main()


def test_legacy_script_exports_only_the_public_worker_entrypoint():
    script = Path(__file__).resolve().parents[1] / "scripts" / "run_external_workers.py"
    spec = importlib.util.spec_from_file_location("run_external_workers", script)
    assert spec is not None and spec.loader is not None
    wrapper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrapper)
    assert wrapper.main is service.main
    assert not hasattr(wrapper, "build_worker_lanes")
