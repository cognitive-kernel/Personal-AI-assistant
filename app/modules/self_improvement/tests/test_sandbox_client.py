from __future__ import annotations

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
    captured = tmp_path / "docker-args.json"
    executable = tmp_path / "fake-docker"
    executable.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "Path = __import__('pathlib').Path\n"
        "Path(os.environ['SELF_IMPROVEMENT_TEST_CAPTURE']).write_text(json.dumps(sys.argv[1:]))\n"
        "print(json.dumps({'status':'passed','files_checked':2}))\n",
        encoding="utf-8",
    )
    executable.chmod(0o755)
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    with _consent_server(_response(True)) as origin:
        monkeypatch.setenv("SELF_IMPROVEMENT_SANDBOX_API_BASE_URL", origin)
        monkeypatch.setenv("SELF_IMPROVEMENT_SANDBOX_ENABLED", "1")
        monkeypatch.setenv("SELF_IMPROVEMENT_DOCKER_EXECUTABLE", str(executable))
        monkeypatch.setenv("SELF_IMPROVEMENT_TEST_CAPTURE", str(captured))
        result = sandbox_client.run_workspace_syntax_check(
            workspace,
            docker_executable=str(executable),
            image="python:3.12-slim@sha256:" + "a" * 64,
            timeout_seconds=5,
            max_output_bytes=4096,
        )

    assert result.status == "succeeded"
    assert json.loads(result.stdout)["status"] == "passed"
    args = json.loads(captured.read_text(encoding="utf-8"))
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


def test_docker_adapter_refuses_to_execute_when_consent_is_inactive(tmp_path, monkeypatch):
    executable = tmp_path / "fake-docker"
    executable.write_text(f"#!{sys.executable}\nraise SystemExit(99)\n", encoding="utf-8")
    executable.chmod(0o755)
    monkeypatch.setenv("SELF_IMPROVEMENT_DOCKER_EXECUTABLE", str(executable))
    monkeypatch.setenv("SELF_IMPROVEMENT_SANDBOX_ENABLED", "0")
    result = sandbox_client.run_workspace_tests(
        tmp_path,
        docker_executable=str(executable),
        image="python:3.12-slim@sha256:" + "a" * 64,
        timeout_seconds=5,
        max_output_bytes=4096,
    )
    assert result.status == "unavailable"
