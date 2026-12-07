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


def test_terminal_cleanup_uses_module_owned_task_runtime_client(tmp_path, monkeypatch):
    from app.modules.sandbox.application import tasks

    executable = tmp_path / "docker"
    executable.write_text("test", encoding="utf-8")
    monkeypatch.setenv("SANDBOX_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_DOCKER_EXECUTABLE", str(executable))
    captured = {}
    monkeypatch.setattr(
        tasks.task_runtime_client,
        "list_terminal_task_ids",
        lambda **kwargs: captured.setdefault("query", kwargs) or [17, 18],
    )

    def fake_cleanup(**kwargs):
        captured["cleanup"] = kwargs
        return runner.SandboxCleanupResult(removed=(), skipped=0, errors=())

    monkeypatch.setattr(runner, "cleanup_orphaned_containers", fake_cleanup)
    tasks.cleanup_terminal_containers()

    assert captured["query"] == {"limit": 1000, "min_terminal_age_seconds": 60}
    assert captured["cleanup"]["terminal_task_ids"] == {"17", "18"} or captured["cleanup"]["terminal_task_ids"] == {17, 18}
