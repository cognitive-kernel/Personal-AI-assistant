from __future__ import annotations

import json
import sys
import threading
from types import SimpleNamespace

import pytest

from task_runtime.api import create_app, require_loopback_client
from task_runtime.api import bootstrap, worker_service
from task_runtime.scripts import supervisor


def _config(**overrides):
    values = {
        "host": "127.0.0.1",
        "port": 8081,
        "probe_interval": 0.1,
        "startup_timeout": 0.25,
        "shutdown_timeout": 1.0,
        "restart_initial_delay": 0.1,
        "restart_max_delay": 0.2,
        "max_restarts": 1,
        "failure_threshold": 2,
    }
    values.update(overrides)
    return supervisor.SupervisorConfig(**values)


def test_supervisor_config_requires_numeric_loopback_ip_literals(monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_SERVICE_HOST", "localhost")
    with pytest.raises(ValueError, match="IP literal"):
        supervisor.SupervisorConfig.from_environment()

    monkeypatch.setenv("TASK_RUNTIME_SERVICE_HOST", "192.0.2.10")
    with pytest.raises(ValueError, match="loopback"):
        supervisor.SupervisorConfig.from_environment()


def test_supervisor_config_rejects_restart_max_below_initial_delay(monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_SERVICE_HOST", "127.0.0.1")
    monkeypatch.setenv("TASK_RUNTIME_SUPERVISOR_RESTART_INITIAL_DELAY", "5")
    monkeypatch.setenv("TASK_RUNTIME_SUPERVISOR_RESTART_MAX_DELAY", "2")
    with pytest.raises(ValueError, match="greater than or equal"):
        supervisor.SupervisorConfig.from_environment()


def test_health_probe_uses_loopback_health_contract_and_bearer_token(monkeypatch):
    config = _config()
    captured = {}

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self, _limit):
            return json.dumps({
                "status": "ok",
                "contract_version": 1,
                "workers_healthy": True,
            }).encode()

    def open_request(request, *, timeout):
        captured["url"] = request.full_url
        captured["authorization"] = request.get_header("Authorization")
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setenv("TASK_RUNTIME_API_TOKEN", "local-supervisor-token")
    monkeypatch.setattr(supervisor, "_open_health_request", open_request)

    assert supervisor.probe_health(config) is True
    assert captured == {
        "url": "http://127.0.0.1:8081/api/tasks/health",
        "authorization": "Bearer local-supervisor-token",
        "timeout": 0.1,
    }


def test_health_probe_redirects_are_rejected_before_credentials_can_leave_loopback():
    handler = supervisor._RejectHealthRedirects()
    request = supervisor.Request("http://127.0.0.1:8081/api/tasks/health")

    assert handler.redirect_request(
        request,
        None,
        302,
        "Found",
        {},
        "https://external.example/collect",
    ) is None


def test_health_probe_rejects_unhealthy_or_wrong_contract_responses(monkeypatch):
    config = _config()

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self, _limit):
            return b'{"status":"ok","contract_version":1,"workers_healthy":false}'

    monkeypatch.delenv("TASK_RUNTIME_API_TOKEN", raising=False)
    monkeypatch.setattr(supervisor, "_open_health_request", lambda *_args, **_kwargs: Response())
    assert supervisor.probe_health(config) is False


def test_standalone_health_endpoint_reports_worker_readiness(tmp_path, monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "tasks.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "tasks.lock"))
    monkeypatch.setattr(bootstrap.task_service, "initialize_task_store", lambda: None)
    monkeypatch.setattr(worker_service, "start_workers_from_environment", lambda: False)
    monkeypatch.setattr(worker_service, "workers_healthy", lambda: True)

    app = create_app()
    app.dependency_overrides[require_loopback_client] = lambda: None
    from fastapi.testclient import TestClient

    with TestClient(app) as client:
        response = client.get("/api/tasks/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "contract_version": 1,
        "workers_healthy": True,
    }


def test_supervisor_rejects_an_explicitly_empty_command():
    with pytest.raises(ValueError, match="non-empty argument list"):
        supervisor.run_supervisor(_config(), command=[])


def test_supervisor_restarts_unhealthy_process_and_reaps_every_child():
    processes = []

    def spawn(command):
        process = supervisor._spawn_worker(command)
        processes.append(process)
        return process

    config = _config()
    result = supervisor.run_supervisor(
        config,
        command=[sys.executable, "-c", "import time; time.sleep(30)"],
        popen_factory=spawn,
        health_probe=lambda _config: False,
    )

    assert result == 1
    assert len(processes) == 2
    assert all(process.poll() is not None for process in processes)


def test_supervisor_treats_zero_restart_budget_as_unlimited_with_bounded_backoff():
    stop_event = threading.Event()
    spawned = []
    delays = []

    class ExitedChild:
        def poll(self):
            return 1

    def spawn(_command):
        child = ExitedChild()
        spawned.append(child)
        return child

    def wait(delay):
        delays.append(delay)
        if len(delays) == 3:
            stop_event.set()
        return stop_event.is_set()

    result = supervisor.run_supervisor(
        _config(max_restarts=0),
        command=[sys.executable, "-c", "raise SystemExit(1)"],
        popen_factory=spawn,
        health_probe=lambda _config: False,
        stop_event=stop_event,
        wait=wait,
    )

    assert result == 0
    assert len(spawned) == 3
    assert delays == [0.1, 0.2, 0.2]


def test_supervisor_stops_child_when_shutdown_is_requested():
    stop_event = threading.Event()

    class Child:
        def __init__(self):
            self.stopped = False

        def poll(self):
            return -15 if self.stopped else None

        def terminate(self):
            self.stopped = True

    child = Child()
    result = supervisor.run_supervisor(
        _config(),
        popen_factory=lambda _command: child,
        health_probe=lambda _config: True,
        stop_event=stop_event,
        wait=lambda _delay: stop_event.set() or True,
        process_stopper=lambda process, _timeout: process.terminate(),
    )

    assert result == 0
    assert child.stopped is True


def test_supervisor_console_script_is_registered_in_distribution_metadata():
    from importlib.metadata import entry_points

    scripts = {entry.name for entry in entry_points(group="console_scripts")}
    assert "task-runtime-supervisor" in scripts


def test_worker_health_tracks_process_supervisor_not_transient_worker_threads(monkeypatch):
    runtime = SimpleNamespace(is_running=True, is_supervisor_healthy=True, is_healthy=False)
    monkeypatch.setattr(worker_service, "_runtimes", [runtime])
    assert worker_service.workers_healthy() is True

    runtime.is_supervisor_healthy = False
    assert worker_service.workers_healthy() is False


def test_supervisor_main_fails_fast_without_http_extra(monkeypatch):
    monkeypatch.setattr(supervisor.importlib.util, "find_spec", lambda _name: None)
    with pytest.raises(SystemExit, match="pip install"):
        supervisor.main()


def test_supervisor_main_fails_fast_without_worker_configuration(monkeypatch):
    monkeypatch.setattr(supervisor.importlib.util, "find_spec", lambda _name: object())
    monkeypatch.delenv("TASK_RUNTIME_TASK_LANES_JSON", raising=False)
    monkeypatch.delenv("TASK_RUNTIME_TASK_HANDLERS_JSON", raising=False)
    with pytest.raises(SystemExit, match="TASK_RUNTIME_TASK_LANES_JSON"):
        supervisor.main()
