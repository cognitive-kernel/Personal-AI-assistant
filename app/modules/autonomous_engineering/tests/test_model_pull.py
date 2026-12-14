from __future__ import annotations

import ast
import io
import time
from pathlib import Path

import pytest

from engineering_module.application import model_pull as pull


def _wait_for_terminal(job_id: str, timeout: float = 3.0):
    deadline = time.monotonic() + timeout
    state = pull.get_model_pull(job_id)
    while state and state["status"] not in {"completed", "failed"} and time.monotonic() < deadline:
        time.sleep(0.01)
        state = pull.get_model_pull(job_id)
    return state


@pytest.fixture(autouse=True)
def reset_pull_state():
    with pull._LOCK:
        pull._JOBS.clear()
        pull._ACTIVE_JOB = None
    yield
    with pull._LOCK:
        pull._JOBS.clear()
        pull._ACTIVE_JOB = None


def test_model_pull_runs_against_injected_loopback_provider(monkeypatch):
    requests = []

    class FakeOpener:
        def open(self, request, timeout):
            requests.append((request, timeout))
            if request.full_url.endswith("/api/pull"):
                return io.BytesIO(
                    b'{"status":"pulling manifest"}\n'
                    b'{"status":"downloading","completed":5,"total":10}\n'
                    b'{"status":"success"}\n'
                )
            return io.BytesIO(b'{"models":[{"name":"example/model:latest"}]}')

    monkeypatch.setattr(pull, "_base_url", lambda: "http://127.0.0.1:11434")
    monkeypatch.setattr(pull.urllib.request, "build_opener", lambda *args: FakeOpener())
    job = pull.start_model_pull("example/model:latest")
    state = _wait_for_terminal(job["job_id"])
    assert state and state["status"] == "completed"
    assert state["progress"] == 100
    assert requests[0][0].full_url == "http://127.0.0.1:11434/api/pull"
    assert requests[1][0].full_url == "http://127.0.0.1:11434/api/tags"


def test_model_pull_rejects_non_loopback_endpoint():
    with pytest.raises(RuntimeError, match="loopback"):
        pull._normalize_loopback_base_url("http://192.0.2.10:11434")


def test_model_pull_rejects_invalid_model_identifiers():
    for model in ("", "../model", "model with spaces", "model:"):
        with pytest.raises(ValueError, match="شناسهٔ مدل"):
            pull.start_model_pull(model)


def test_model_pull_implementation_has_no_host_or_cross_module_imports():
    module_root = Path(__file__).resolve().parents[1]
    source = (module_root / "application" / "model_pull.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module or "")
    assert not any(name == "app" or name.startswith("app.") for name in imported)
