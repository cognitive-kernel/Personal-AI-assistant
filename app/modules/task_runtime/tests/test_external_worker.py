from __future__ import annotations

import ast
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import task_runtime.api as task_api
from task_runtime.scripts import external_worker
from task_runtime.scripts.external_worker import _loopback_host, _port


def test_external_worker_entrypoint_has_no_host_or_sibling_imports():
    source = Path(__file__).parents[1] / "scripts" / "external_worker.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    assert not any(name == "app.host" or name.startswith("app.host.") for name in imported)
    assert not any(name.startswith("app.modules.") for name in imported)


@pytest.mark.parametrize("host", ["127.0.0.1", "::1", "localhost"])
def test_external_worker_accepts_loopback_hosts(host):
    assert _loopback_host(host) == host


@pytest.mark.parametrize("host", ["0.0.0.0", "192.0.2.1", "example.com", ""])
def test_external_worker_rejects_non_loopback_hosts(host):
    with pytest.raises(ValueError, match="loopback"):
        _loopback_host(host)


@pytest.mark.parametrize(("raw", "expected"), [("1", 1), ("8081", 8081), ("65535", 65535)])
def test_external_worker_validates_port(raw, expected):
    assert _port(raw) == expected


@pytest.mark.parametrize("raw", ["0", "65536", "abc", "", "-1"])
def test_external_worker_rejects_invalid_port(raw):
    with pytest.raises(ValueError, match="1 to 65535"):
        _port(raw)


def test_main_starts_workers_runs_api_and_stops_workers(monkeypatch):
    calls = []
    app = object()

    class FakeUvicorn:
        @staticmethod
        def run(actual_app, **kwargs):
            calls.append(("serve", actual_app, kwargs))

    monkeypatch.setitem(sys.modules, "uvicorn", FakeUvicorn)
    monkeypatch.setattr(task_api, "create_app", lambda: app)
    monkeypatch.setattr(
        task_api, "start_workers_from_environment",
        lambda: calls.append(("start",)) or True,
    )
    monkeypatch.setattr(
        task_api, "stop_workers",
        lambda *, timeout: calls.append(("stop", timeout)) or True,
    )
    monkeypatch.setenv("TASK_RUNTIME_SERVICE_HOST", "127.0.0.1")
    monkeypatch.setenv("TASK_RUNTIME_SERVICE_PORT", "8081")

    external_worker.main()

    assert calls[0] == ("start",)
    assert calls[1][0:2] == ("serve", app)
    assert calls[1][2]["host"] == "127.0.0.1"
    assert calls[1][2]["port"] == 8081
    assert calls[2] == ("stop", 15.0)


def test_main_stops_workers_when_api_server_raises(monkeypatch):
    calls = []

    class FakeUvicorn:
        @staticmethod
        def run(_app, **_kwargs):
            calls.append("serve")
            raise RuntimeError("injected server failure")

    monkeypatch.setitem(sys.modules, "uvicorn", FakeUvicorn)
    monkeypatch.setattr(task_api, "create_app", lambda: object())
    monkeypatch.setattr(
        task_api, "start_workers_from_environment",
        lambda: calls.append("start") or True,
    )
    monkeypatch.setattr(
        task_api, "stop_workers",
        lambda *, timeout: calls.append(("stop", timeout)) or True,
    )
    monkeypatch.setenv("TASK_RUNTIME_SERVICE_HOST", "127.0.0.1")
    monkeypatch.setenv("TASK_RUNTIME_SERVICE_PORT", "8081")

    with pytest.raises(RuntimeError, match="injected server failure"):
        external_worker.main()

    assert calls == ["start", "serve", ("stop", 15.0)]
