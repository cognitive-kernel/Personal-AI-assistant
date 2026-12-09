from __future__ import annotations

import json
import os
import sys
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from experience.infrastructure import http_clients, sandbox_client


class PeerState:
    def __init__(self):
        self.requests = []
        self.task = {
            "id": 41,
            "task_type": "experience.run_test",
            "status": "running",
            "worker_id": "worker-1",
            "lease_epoch": 9,
            "payload": {"experience_id": 7},
            "checkpoint": {"phase": "started"},
        }


@contextmanager
def _peer_server(state: PeerState | None = None):
    state = state or PeerState()

    class Handler(BaseHTTPRequestHandler):
        def _payload(self):
            length = int(self.headers.get("content-length", "0"))
            if length > 1_000_000:
                raise ValueError("too large")
            raw = self.rfile.read(length) if length else b"{}"
            return json.loads(raw.decode("utf-8"))

        def _send(self, status_code, value):
            raw = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            state.requests.append(("GET", self.path, None))
            if self.path == "/api/tasks/v1/41":
                return self._send(200, {"contract_version": 1, "task": state.task})
            if self.path == "/api/tasks/v1/by-dedupe-key/test-key":
                return self._send(200, state.task)
            if self.path == "/api/sandbox/consent":
                return self._send(200, {
                    "contract_version": 1,
                    "consent": {"enabled": True, "consented_at": "2026-12-08T00:00:00Z"},
                    "runtime_configured": True,
                    "execution_enabled": True,
                })
            return self._send(404, {"detail": "not found"})

        def do_POST(self):
            try:
                payload = self._payload()
            except Exception:
                return self._send(400, {"detail": "invalid"})
            state.requests.append(("POST", self.path, payload))
            if self.path == "/api/tasks/v1/managed":
                return self._send(202, {
                    "id": 77,
                    "task_type": payload["task_type"],
                    "status": "queued",
                    "worker_id": None,
                    "lease_epoch": 0,
                    "payload": payload["payload"],
                })
            if self.path == "/api/tasks/v1/41/checkpoint":
                return self._send(200, {
                    "contract_version": 1,
                    "task": {
                        **state.task,
                        "checkpoint": payload["checkpoint"],
                    },
                })
            if self.path == "/api/research/v1/sources/fetch":
                return self._send(200, {
                    "contract_version": 1,
                    "source": {
                        "url": payload["url"],
                        "title": "Official guide",
                        "text": "The official documentation describes a stable interface.",
                        "publication_date": "2026-11-01",
                        "last_updated": "2026-12-01",
                    },
                })
            if self.path == "/api/llm/v1/chat":
                return self._send(200, {"response": "A bounded hypothesis draft."})
            if self.path == "/api/llm/v1/embeddings":
                return self._send(200, {"embeddings": [[0.1, 0.2, 0.3] for _ in payload["texts"]]})
            return self._send(404, {"detail": "not found"})

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", state
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()


def _enable_all(monkeypatch, origin):
    monkeypatch.setenv("EXPERIENCE_TASK_RUNTIME_ENABLED", "1")
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", origin)
    monkeypatch.setenv("EXPERIENCE_RESEARCH_ENABLED", "1")
    monkeypatch.setenv("EXPERIENCE_RESEARCH_API_BASE_URL", origin)
    monkeypatch.setenv("EXPERIENCE_LLM_ENABLED", "1")
    monkeypatch.setenv("EXPERIENCE_LLM_API_BASE_URL", origin)
    monkeypatch.setenv("EXPERIENCE_SANDBOX_ENABLED", "1")
    monkeypatch.setenv("EXPERIENCE_SANDBOX_API_BASE_URL", origin)


def test_task_runtime_http_contract_active_managed_task_and_checkpoint(monkeypatch):
    with _peer_server() as (origin, state):
        _enable_all(monkeypatch, origin)
        task = http_clients.task_runtime.get_task(41)
        assert task["id"] == 41
        assert http_clients.task_runtime.get_task_by_dedupe_key("test-key")["worker_id"] == "worker-1"

        created = http_clients.task_runtime.create_task(
            "experience.run_test",
            {"experience_id": 9},
            priority=5,
            max_attempts=1,
            dedupe_key="experience-test-9",
        )
        assert created["id"] == 77

        context = http_clients.RemoteTaskContext(
            task_id=41,
            worker_id="worker-1",
            lease_epoch=9,
        )
        context.assert_current(
            expected_task_type="experience.run_test",
            expected_payload={"experience_id": 7},
        )
        result = context.checkpoint({"phase": "test-running"})
        assert result["checkpoint"] == {"phase": "test-running"}

        managed = next(
            payload for method, path, payload in state.requests
            if method == "POST" and path == "/api/tasks/v1/managed"
        )
        assert managed["contract_version"] == 1
        assert managed["task_type"] == "experience.run_test"
        assert managed["dedupe_key"] == "experience-test-9"
        checkpoint = next(
            payload for method, path, payload in state.requests
            if method == "POST" and path == "/api/tasks/v1/41/checkpoint"
        )
        assert checkpoint["worker_id"] == "worker-1"
        assert checkpoint["lease_epoch"] == 9


def test_research_http_contract_active_and_versioned(monkeypatch):
    with _peer_server() as (origin, state):
        _enable_all(monkeypatch, origin)
        result = http_clients.research.fetch_public_document(
            "https://docs.example.org/api",
            "Official guide",
            max_chars=5000,
        )
        assert result.title == "Official guide"
        assert result.publication_date == "2026-11-01"
        request = next(payload for method, path, payload in state.requests if path == "/api/research/v1/sources/fetch")
        assert request["contract_version"] == 1
        assert request["max_chars"] == 5000


def test_llm_runtime_chat_and_embeddings_http_contract_active(monkeypatch):
    with _peer_server() as (origin, state):
        _enable_all(monkeypatch, origin)
        answer = http_clients.llm_runtime.chat(
            "Draft a bounded hypothesis.",
            system_prompt="Do not claim verification.",
            purpose="research_plan",
        )
        vectors = http_clients.llm_runtime.embed(["one", "two"], model="test-embedding-model")
        assert answer == "A bounded hypothesis draft."
        assert vectors == [[0.1, 0.2, 0.3], [0.1, 0.2, 0.3]]
        paths = [path for method, path, _payload in state.requests if method == "POST"]
        assert "/api/llm/v1/chat" in paths
        assert "/api/llm/v1/embeddings" in paths


def test_sandbox_consent_http_contract_active_and_inactive(monkeypatch):
    with _peer_server() as (origin, _state):
        _enable_all(monkeypatch, origin)
        assert sandbox_client.get_consent_status()["contract_version"] == 1
        assert sandbox_client.is_enabled() is True
        monkeypatch.setenv("EXPERIENCE_SANDBOX_ENABLED", "0")
        assert sandbox_client.get_consent_status() is None
        assert sandbox_client.is_enabled() is False


def test_optional_peer_flags_disabled_fail_closed_with_typed_errors(monkeypatch):
    for key in (
        "EXPERIENCE_TASK_RUNTIME_ENABLED",
        "EXPERIENCE_RESEARCH_ENABLED",
        "EXPERIENCE_LLM_ENABLED",
        "EXPERIENCE_SANDBOX_ENABLED",
    ):
        monkeypatch.setenv(key, "0")

    with pytest.raises(http_clients.TaskRuntimeUnavailable):
        http_clients.task_runtime.get_task(41)
    with pytest.raises(http_clients.ResearchUnavailable):
        http_clients.research.fetch_public_document("https://docs.example.org/api")
    with pytest.raises(http_clients.LLMUnavailable):
        http_clients.llm_runtime.chat("hello")
    assert sandbox_client.is_enabled() is False
    with pytest.raises(sandbox_client.SandboxUnavailable):
        sandbox_client.run_test_harness("assert True")


def test_optional_peers_unreachable_return_typed_unavailable_errors(monkeypatch):
    _enable_all(monkeypatch, "http://127.0.0.1:1")
    with pytest.raises(http_clients.TaskRuntimeUnavailable):
        http_clients.task_runtime.get_task(41)
    with pytest.raises(http_clients.ResearchUnavailable):
        http_clients.research.fetch_public_document("https://docs.example.org/api")
    with pytest.raises(http_clients.LLMUnavailable):
        http_clients.llm_runtime.chat("hello")
    assert sandbox_client.get_consent_status() is None
    assert sandbox_client.is_enabled() is False


def test_experience_docker_runner_uses_hardened_flags_and_current_consent(tmp_path, monkeypatch):
    capture = tmp_path / "docker-args.json"
    executable = tmp_path / "fake-docker"
    # The executable is only a validated path in this unit test. Do not run a
    # POSIX shebang script: Windows cannot execute that file format.
    executable.write_text("test double", encoding="utf-8")

    class FakeProcess:
        returncode = 0

        def communicate(self, timeout=None):
            return b"harness completed\\n", b""

        def poll(self):
            return self.returncode

        def kill(self):
            self.returncode = -9

        def wait(self):
            return self.returncode

    def fake_popen(args, **kwargs):
        capture.write_text(json.dumps(args[1:]), encoding="utf-8")
        assert kwargs["shell"] is False
        assert kwargs["stdin"] == sandbox_client.subprocess.DEVNULL
        return FakeProcess()

    monkeypatch.setattr(sandbox_client.subprocess, "Popen", fake_popen)

    with _peer_server() as (origin, _state):
        _enable_all(monkeypatch, origin)
        monkeypatch.setenv("EXPERIENCE_SANDBOX_DOCKER_EXECUTABLE", str(executable))
        monkeypatch.setenv("EXPERIENCE_SANDBOX_TEST_IMAGE", "python:3.12-slim@sha256:" + "a" * 64)
        assert sandbox_client.is_configured()
        result = sandbox_client.run_test_harness("assert 2 + 2 == 4", timeout_seconds=5)
        assert result["execution_status"] == "succeeded"
        args = json.loads(capture.read_text(encoding="utf-8"))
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


def test_experience_rejects_mutable_or_non_official_test_images():
    assert sandbox_client.is_valid_image_reference("python:3.12-slim@sha256:" + "a" * 64)
    assert not sandbox_client.is_valid_image_reference("python:latest")
    assert not sandbox_client.is_valid_image_reference(
        "evil.example/python:3.12@sha256:" + "a" * 64
    )


def test_learning_retained_knowledge_http_contract_active(monkeypatch):
    state = {"requests": []}

    class LearningHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            state["requests"].append(self.path)
            payload = json.dumps({
                "contract_version": 1,
                "item": {
                    "id": 71,
                    "topic": "Runtime",
                    "content": "A retained, reviewed observation.",
                    "version": 4,
                    "status": "retained_after_review",
                },
            }).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), LearningHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        from experience.infrastructure import learning_client
        monkeypatch.setenv("EXPERIENCE_LEARNING_ENABLED", "1")
        monkeypatch.setenv(
            "EXPERIENCE_LEARNING_API_BASE_URL",
            f"http://127.0.0.1:{server.server_port}",
        )
        item = learning_client.get_retained_knowledge_item(71)
        assert item == {
            "id": 71,
            "topic": "Runtime",
            "content": "A retained, reviewed observation.",
            "version": 4,
            "status": "retained_after_review",
        }
        assert state["requests"] == ["/api/learning/v1/retained-knowledge/71"]
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()


def test_learning_retained_knowledge_http_contract_disabled_and_unavailable(monkeypatch):
    from experience.infrastructure import learning_client
    monkeypatch.setenv("EXPERIENCE_LEARNING_ENABLED", "0")
    monkeypatch.setenv(
        "EXPERIENCE_LEARNING_API_BASE_URL", "http://127.0.0.1:1"
    )
    assert learning_client.get_retained_knowledge_item(71) is None

    monkeypatch.setenv("EXPERIENCE_LEARNING_ENABLED", "1")
    assert learning_client.get_retained_knowledge_item(71) is None
