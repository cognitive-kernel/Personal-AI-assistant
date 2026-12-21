from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys

import pytest

MODULE_ROOT = Path(__file__).resolve().parents[1] / "app" / "modules"
sys.path.insert(0, str(MODULE_ROOT))

from app.modules.task_runtime.api import worker_service
from task_runtime.scripts import external_worker


def test_external_service_starts_worker_lanes_from_explicit_endpoint_configuration(monkeypatch):
    captured = []
    lanes = [{
        "handlers": {"chat.task": {"url": "http://127.0.0.1:8000/chat/execute"}},
        "worker_count": 2,
        "worker_prefix": "chat-worker",
        "restrict_task_types": True,
    }]
    monkeypatch.setenv("TASK_RUNTIME_TASK_LANES_JSON", json.dumps(lanes))
    monkeypatch.delenv("TASK_RUNTIME_TASK_HANDLERS_JSON", raising=False)
    monkeypatch.setattr(worker_service, "start_worker_lanes", lambda value: captured.extend(value))

    assert worker_service.start_workers_from_environment() is True
    assert captured == lanes


def test_external_service_rejects_invalid_lane_json(monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_TASK_LANES_JSON", "{")
    with pytest.raises(ValueError, match="TASK_RUNTIME_TASK_LANES_JSON"):
        worker_service.start_workers_from_environment()


def test_external_service_returns_false_without_explicit_handler_configuration(monkeypatch):
    monkeypatch.delenv("TASK_RUNTIME_TASK_LANES_JSON", raising=False)
    monkeypatch.delenv("TASK_RUNTIME_TASK_HANDLERS_JSON", raising=False)
    assert worker_service.start_workers_from_environment() is False


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "192.168.1.10"])
def test_external_service_rejects_non_loopback_bind_addresses(host):
    with pytest.raises(ValueError, match="loopback"):
        external_worker._loopback_host(host)


@pytest.mark.parametrize("port", ["0", "65536", "invalid"])
def test_external_service_rejects_invalid_ports(port):
    with pytest.raises(ValueError, match="TASK_RUNTIME_SERVICE_PORT"):
        external_worker._port(port)


def test_legacy_script_exports_only_the_public_worker_entrypoint():
    script = Path(__file__).resolve().parents[1] / "scripts" / "run_external_workers.py"
    spec = importlib.util.spec_from_file_location("run_external_workers", script)
    assert spec is not None and spec.loader is not None
    wrapper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrapper)
    assert wrapper.main is external_worker.main
    assert not hasattr(wrapper, "build_worker_lanes")
