from pathlib import Path

from app.modules.sandbox import handler_from_environment
from app.modules.sandbox import consent, runner


class Context:
    task_id = 17

    def __init__(self):
        self.checkpoints = []

    def checkpoint(self, value):
        self.checkpoints.append(value)

    def control_status(self):
        return "running"


def test_portable_task_handler_runs_with_only_injected_context_and_module_ports(tmp_path, monkeypatch):
    executable = tmp_path / "docker"
    executable.write_text("test", encoding="utf-8")
    monkeypatch.setenv("SANDBOX_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_DOCKER_EXECUTABLE", str(executable))
    monkeypatch.setenv("SANDBOX_PYTHON_IMAGE", "python:3.12-slim@sha256:" + "a" * 64)
    monkeypatch.setattr(consent, "is_enabled", lambda: True)

    captured = {}

    def fake_run(source, **kwargs):
        captured["source"] = source
        captured.update(kwargs)
        return runner.SandboxResult("succeeded", 0, "ok", "", 4)

    monkeypatch.setattr(runner, "run_python", fake_run)
    handler = handler_from_environment()
    assert handler is not None
    context = Context()
    result = handler({"source_code": "print('portable')"}, None, context)

    assert result["execution_status"] == "succeeded"
    assert result["source_sha256"]
    assert captured["task_id"] == 17
    assert captured["docker_executable"] == executable
    assert len(context.checkpoints) == 2


def test_portable_task_handler_requires_consent_before_checkpoint(tmp_path, monkeypatch):
    executable = tmp_path / "docker"
    executable.write_text("test", encoding="utf-8")
    monkeypatch.setenv("SANDBOX_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_DOCKER_EXECUTABLE", str(executable))
    monkeypatch.setenv("SANDBOX_PYTHON_IMAGE", "python:3.12-slim@sha256:" + "a" * 64)
    monkeypatch.setattr(consent, "is_enabled", lambda: False)

    context = Context()
    handler = handler_from_environment()
    try:
        handler({"source_code": "print('blocked')"}, None, context)
    except ValueError as exc:
        assert "explicit" in str(exc)
    else:
        raise AssertionError("Sandbox execution should require explicit consent.")
    assert context.checkpoints == []
