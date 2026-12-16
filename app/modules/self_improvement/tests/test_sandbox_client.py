from __future__ import annotations

import io
import json
import os
import sys
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from self_improvement.infrastructure import sandbox_client


@contextmanager
def _consent_server(body):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            payload = json.dumps(self.server.payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.payload = body
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()


def _response(enabled):
    return {
        "contract_version": 1,
        "consent": {"enabled": enabled},
        "runtime_configured": True,
        "execution_enabled": enabled,
    }


def test_sandbox_consent_http_contract_active_and_inactive(monkeypatch):
    with _consent_server(_response(True)) as origin:
        monkeypatch.setenv("SELF_IMPROVEMENT_SANDBOX_API_BASE_URL", origin)
        monkeypatch.setenv("SELF_IMPROVEMENT_SANDBOX_ENABLED", "1")
        assert sandbox_client.get_consent_status()["contract_version"] == 1
        assert sandbox_client.is_enabled() is True

    with _consent_server(_response(False)) as origin:
        monkeypatch.setenv("SELF_IMPROVEMENT_SANDBOX_API_BASE_URL", origin)
        assert sandbox_client.is_enabled() is False


def test_sandbox_consent_unavailable_or_invalid_contract_fails_closed(monkeypatch):
    with _consent_server({"contract_version": 99, "execution_enabled": True}) as origin:
        monkeypatch.setenv("SELF_IMPROVEMENT_SANDBOX_API_BASE_URL", origin)
        monkeypatch.setenv("SELF_IMPROVEMENT_SANDBOX_ENABLED", "1")
        assert sandbox_client.get_consent_status() is None
        assert sandbox_client.is_enabled() is False

    monkeypatch.setenv("SELF_IMPROVEMENT_SANDBOX_API_BASE_URL", "http://192.0.2.10:8000")
    assert sandbox_client.get_consent_status() is None
    monkeypatch.setenv("SELF_IMPROVEMENT_SANDBOX_ENABLED", "0")
    assert sandbox_client.is_enabled() is False


def test_digest_pinned_official_python_image_is_required():
    assert sandbox_client.is_valid_test_image_reference(
        "python:3.12-slim@sha256:" + "a" * 64
    )
    assert sandbox_client.is_valid_test_image_reference(
        "docker.io/library/python:3.12@sha256:" + "0" * 64
    )
    assert not sandbox_client.is_valid_test_image_reference("python:latest")
    assert not sandbox_client.is_valid_test_image_reference(
        "evil.example/python:3.12@sha256:" + "a" * 64
    )


def test_docker_adapter_uses_hardened_arguments_and_versioned_active_consent(tmp_path, monkeypatch):
    captured = {}
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    class FakeProcess:
        def __init__(self):
            self.stdout = io.BytesIO(b'{"status":"passed","files_checked":2}\\n')
            self.stderr = io.BytesIO()
            self.returncode = 0

        def poll(self):
            return self.returncode

        def wait(self):
            return self.returncode

        def kill(self):
            self.returncode = -9

    def fake_popen(args, **kwargs):
        captured["args"] = args
        captured["kwargs"] = kwargs
        return FakeProcess()

    monkeypatch.setattr(sandbox_client.subprocess, "Popen", fake_popen)
    with _consent_server(_response(True)) as origin:
        monkeypatch.setenv("SELF_IMPROVEMENT_SANDBOX_API_BASE_URL", origin)
        monkeypatch.setenv("SELF_IMPROVEMENT_SANDBOX_ENABLED", "1")
        monkeypatch.setenv("SELF_IMPROVEMENT_DOCKER_EXECUTABLE", sys.executable)
        result = sandbox_client.run_workspace_syntax_check(
            workspace,
            docker_executable=sys.executable,
            image="python:3.12-slim@sha256:" + "a" * 64,
            timeout_seconds=5,
            max_output_bytes=4096,
        )

    assert result.status == "succeeded"
    assert json.loads(result.stdout)["status"] == "passed"
    args = captured["args"][1:]
    assert captured["kwargs"]["shell"] is False
    for expected in (
        ["--network", "none"],
        ["--read-only"],
        ["--cap-drop", "ALL"],
        ["--security-opt", "no-new-privileges"],
        ["--pids-limit", "64"],
        ["--memory", "1g"],
        ["--cpus", "2"],
        ["--mount"],
    ):
        assert any(args[index:index + len(expected)] == expected for index in range(len(args)))


def test_docker_adapter_enforces_combined_stdout_stderr_limit(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    class FakeProcess:
        def __init__(self):
            self.stdout = io.BytesIO(b"x" * 4097)
            self.stderr = io.BytesIO(b"y" * 2048)
            self.returncode = None
            self.killed = False

        def poll(self):
            return self.returncode

        def wait(self):
            return self.returncode

        def kill(self):
            self.killed = True
            self.returncode = -9

    process = FakeProcess()
    monkeypatch.setattr(sandbox_client.subprocess, "Popen", lambda *_args, **_kwargs: process)
    monkeypatch.setattr(sandbox_client, "is_enabled", lambda: True)
    monkeypatch.setenv("SELF_IMPROVEMENT_DOCKER_EXECUTABLE", sys.executable)

    result = sandbox_client._run_workspace(
        workspace,
        image="python:3.12-slim@sha256:" + "a" * 64,
        command=["python", "-c", "pass"],
        timeout_seconds=5,
        max_output_bytes=4096,
    )

    assert result.status == "output_limit_exceeded"
    assert process.killed is True
    assert len(result.stdout.encode("utf-8")) + len(result.stderr.encode("utf-8")) <= 4096


def test_docker_adapter_kills_process_when_consent_is_revoked(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    class FakeProcess:
        def __init__(self):
            self.stdout = io.BytesIO()
            self.stderr = io.BytesIO()
            self.returncode = None
            self.killed = False

        def poll(self):
            return self.returncode

        def wait(self):
            return self.returncode

        def kill(self):
            self.killed = True
            self.returncode = -9

    process = FakeProcess()
    monkeypatch.setattr(sandbox_client.subprocess, "Popen", lambda *_args, **_kwargs: process)
    consent = iter((True, False))
    monkeypatch.setattr(sandbox_client, "is_enabled", lambda: next(consent))
    monkeypatch.setenv("SELF_IMPROVEMENT_DOCKER_EXECUTABLE", sys.executable)

    result = sandbox_client._run_workspace(
        workspace,
        image="python:3.12-slim@sha256:" + "a" * 64,
        command=["python", "-c", "pass"],
        timeout_seconds=5,
        max_output_bytes=4096,
    )

    assert result.status == "unavailable"
    assert process.killed is True
    assert "consent" in result.reason.lower()


def test_docker_adapter_kills_process_when_time_limit_expires(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    class FakeProcess:
        def __init__(self):
            self.stdout = io.BytesIO()
            self.stderr = io.BytesIO()
            self.returncode = None
            self.killed = False

        def poll(self):
            return self.returncode

        def wait(self):
            return self.returncode

        def kill(self):
            self.killed = True
            self.returncode = -9

    process = FakeProcess()
    monkeypatch.setattr(sandbox_client.subprocess, "Popen", lambda *_args, **_kwargs: process)
    monkeypatch.setattr(sandbox_client, "is_enabled", lambda: True)
    monkeypatch.setenv("SELF_IMPROVEMENT_DOCKER_EXECUTABLE", sys.executable)

    result = sandbox_client._run_workspace(
        workspace,
        image="python:3.12-slim@sha256:" + "a" * 64,
        command=["python", "-c", "pass"],
        timeout_seconds=1,
        max_output_bytes=4096,
    )

    assert result.status == "timed_out"
    assert process.killed is True


def test_docker_adapter_refuses_to_execute_when_consent_is_inactive(tmp_path, monkeypatch):
    monkeypatch.setenv("SELF_IMPROVEMENT_DOCKER_EXECUTABLE", sys.executable)
    monkeypatch.setenv("SELF_IMPROVEMENT_SANDBOX_ENABLED", "0")
    monkeypatch.setattr(
        sandbox_client.subprocess,
        "Popen",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("Docker must not start")),
    )
    result = sandbox_client.run_workspace_tests(
        tmp_path,
        docker_executable=sys.executable,
        image="python:3.12-slim@sha256:" + "a" * 64,
        timeout_seconds=5,
        max_output_bytes=4096,
    )
    assert result.status == "unavailable"
